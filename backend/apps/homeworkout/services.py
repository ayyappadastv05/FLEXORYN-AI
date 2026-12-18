"""Flexoryn Home: members record home workouts with the phone camera. Only the summary is stored, never video or images.
A member sees their own data. Their assigned trainer sees the summaries only while the member allows sharing. Admins and technicians see nothing."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.utils import timezone

from apps.accounts.models import ClientProfile, Role
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.notifications.services import notify

from . import engine
from .catalog import CATALOG, SAFETY
from .models import HomeAssignment, HomeExercise, HomeWorkoutSession, HomeWorkoutSettings, MovementAnalysis, RepetitionRecord

MAX_REPS, MAX_SECONDS = 300, 3 * 3600
NOTICE = ('Flexoryn Home gives basic movement feedback from your phone camera. It is not medical advice and cannot detect injuries or health conditions. '
          'Stop if you feel pain or discomfort. Your video is processed on your phone and is never saved or uploaded; only the summary (reps, angles, feedback) is stored.')


def sync_catalog():
    """Keep the live library aligned with the curated catalog without deleting workout history."""
    desired_slugs = []
    for e in CATALOG:
        slug = e['slug']
        desired_slugs.append(slug)
        defaults = {k: v for k, v in e.items() if k != 'slug'}
        defaults['is_active'] = True
        obj, created = HomeExercise.objects.get_or_create(slug=slug, defaults=defaults)
        if not created:
            changed = []
            for field, value in defaults.items():
                if getattr(obj, field) != value:
                    setattr(obj, field, value)
                    changed.append(field)
            if changed:
                obj.save(update_fields=[*changed, 'updated_at'])

    # Retire unselected exercises, but retain their rows so older sessions and receipts remain readable.
    HomeExercise.objects.exclude(slug__in=desired_slugs).update(is_active=False)
    HomeAssignment.objects.filter(is_active=True).exclude(exercise__slug__in=desired_slugs).update(is_active=False)


def exercises():
    sync_catalog()
    return HomeExercise.objects.filter(is_active=True)


def client_of(user):
    return ClientProfile.objects.select_related('user', 'assigned_trainer__user').get(user=user)


def settings_for(client):
    obj, _ = HomeWorkoutSettings.objects.get_or_create(client=client)
    return obj


def settings_data(client):
    s = settings_for(client)
    return {'camera_consent': s.camera_consent_at is not None, 'camera_consent_at': s.camera_consent_at, 'share_with_trainer': s.share_with_trainer,
            'has_trainer': client.assigned_trainer_id is not None, 'notice': NOTICE}


def accept_consent(user, client, request=None):
    s = settings_for(client)
    if s.camera_consent_at is None:
        s.camera_consent_at = timezone.now()
        s.save(update_fields=['camera_consent_at', 'updated_at'])
        audit(user, 'home_workout.consent', s, request)
    return settings_data(client)


def update_settings(user, client, share, request=None):
    s = settings_for(client)
    s.share_with_trainer = bool(share)
    s.save(update_fields=['share_with_trainer', 'updated_at'])
    audit(user, 'home_workout.sharing', s, request, share_with_trainer=s.share_with_trainer)
    return settings_data(client)


def withdraw_consent(user, client, request=None):
    s = settings_for(client)
    s.camera_consent_at = None
    s.save(update_fields=['camera_consent_at', 'updated_at'])
    audit(user, 'home_workout.consent_withdrawn', s, request)
    return settings_data(client)


# ---- saving a workout -------------------------------------------------------------------------------------------------------------------
def _clean_records(records):
    out = []
    for i, r in enumerate(records, 1):
        try:
            min_angle, dur = float(r['min_angle']), int(r['duration_ms'])
        except (KeyError, TypeError, ValueError):
            raise ServiceError(f'Repetition {i} is not valid.')
        if not (0 <= min_angle <= 180) or not (0 < dur <= 120_000):
            raise ServiceError(f'Repetition {i} has values outside the possible range.')
        issues = [str(x)[:30] for x in (r.get('issues') or [])][:8]
        out.append({'index': i, 'min_angle': round(min_angle, 1), 'duration_ms': dur, 'issues': issues})
    return out


@transaction.atomic
def save_session(user, client, data, request=None):
    ex = HomeExercise.objects.filter(pk=data['exercise'], is_active=True).first()
    if ex is None:
        raise ServiceError('Exercise not found.', 404)
    source = data.get('source', 'camera')
    if source == 'camera' and settings_for(client).camera_consent_at is None:
        raise ServiceError('Accept the camera notice before recording a workout.', 403)
    records = _clean_records(data.get('records') or [])
    if len(records) > MAX_REPS:
        raise ServiceError(f'A session can hold at most {MAX_REPS} repetitions.')
    if data['duration_seconds'] > MAX_SECONDS:
        raise ServiceError('A session can last at most 3 hours.')
    now = timezone.now()
    started = data['started_at']
    if started > now + timedelta(minutes=5) or started < now - timedelta(days=2):
        raise ServiceError('The start time is not valid.')
    assignment = None
    if data.get('assignment'):
        assignment = HomeAssignment.objects.filter(pk=data['assignment'], client=client, is_active=True).first()
        if assignment is None:
            raise ServiceError('That assignment was not found or is already finished.', 404)
        if assignment.exercise_id != ex.pk:
            raise ServiceError('This exercise does not match the assignment.')
    session = HomeWorkoutSession.objects.create(
        client=client, exercise=ex, assignment=assignment, source=source, started_at=started, duration_seconds=data['duration_seconds'], reps=len(records),
        target_reps=assignment.target_reps if assignment else data.get('target_reps'), status=data.get('status', 'completed'), notes=(data.get('notes') or '')[:300])
    RepetitionRecord.objects.bulk_create([RepetitionRecord(session=session, **r) for r in records])
    MovementAnalysis.objects.create(session=session, **engine.summarise(ex.config, records))
    audit(user, 'home_workout.session_saved', session, request, exercise=ex.slug, reps=session.reps, source=source)
    if assignment and session.reps >= assignment.target_reps:
        assignment.is_active, assignment.completed_at = False, now
        assignment.save(update_fields=['is_active', 'completed_at', 'updated_at'])
        if settings_for(client).share_with_trainer:
            notify(assignment.trainer.user, f'{client.user.full_name} finished a home workout',
                   f'{ex.name}: {session.reps} of {assignment.target_reps} reps.', 'workout', f'/trainer/clients/{client.pk}')
    return session


def delete_session(user, client, pk, request=None):
    s = HomeWorkoutSession.objects.filter(pk=pk, client=client).first()
    if s is None:
        raise ServiceError('Session not found.', 404)
    audit(user, 'home_workout.session_deleted', s, request)
    s.delete()


def sessions_for(client, limit=50):
    return (HomeWorkoutSession.objects.filter(client=client).select_related('exercise', 'analysis').order_by('-started_at', '-id')[:limit])


def session_for(client, pk):
    s = HomeWorkoutSession.objects.filter(pk=pk, client=client).select_related('exercise', 'analysis').prefetch_related('rep_records').first()
    if s is None:
        raise ServiceError('Session not found.', 404)
    return s


def stats(client):
    qs = HomeWorkoutSession.objects.filter(client=client)
    week = qs.filter(started_at__gte=timezone.now() - timedelta(days=7))
    tot = qs.aggregate(n=Count('id'), reps=Sum('reps'), secs=Sum('duration_seconds'))
    return {'sessions': tot['n'] or 0, 'total_reps': tot['reps'] or 0, 'total_minutes': round((tot['secs'] or 0) / 60),
            'week_sessions': week.count(), 'week_reps': week.aggregate(r=Sum('reps'))['r'] or 0,
            'avg_clean_percent': _clean_percent(qs)}


def _clean_percent(qs):
    a = MovementAnalysis.objects.filter(session__in=qs).aggregate(c=Sum('clean_reps'))['c']
    reps = qs.aggregate(r=Sum('reps'))['r']
    return round(100 * a / reps) if a is not None and reps else None


# ---- trainer ----------------------------------------------------------------------------------------------------------------------------
def trainer_client(user, client_id):
    """The client, if they are assigned to this trainer."""
    try:
        client_id = int(client_id)
    except (TypeError, ValueError):
        raise ServiceError('Choose a valid client.')
    if not 0 < client_id < 2**31:
        raise ServiceError('Client not found.', 404)
    client = ClientProfile.objects.select_related('user', 'assigned_trainer__user').filter(pk=client_id).first()
    if client is None:
        raise ServiceError('Client not found.', 404)
    if client.assigned_trainer is None or client.assigned_trainer.user_id != user.pk:
        raise ServiceError('This client is not assigned to you.', 403)
    return client


def trainer_overview(user, client_id):
    client = trainer_client(user, client_id)
    shared = settings_for(client).share_with_trainer
    assignments = HomeAssignment.objects.filter(client=client, trainer=client.assigned_trainer, is_active=True, exercise__is_active=True).select_related('exercise').order_by('-id')[:20]
    return client, shared, assignments, (list(sessions_for(client, 15)) if shared else []), (stats(client) if shared else None)


def assign(user, client_id, data, request=None):
    client = trainer_client(user, client_id)
    ex = HomeExercise.objects.filter(pk=data['exercise'], is_active=True).first()
    if ex is None:
        raise ServiceError('Exercise not found.', 404)
    if HomeAssignment.objects.filter(client=client, exercise=ex, is_active=True).exists():
        raise ServiceError('This client already has this exercise assigned. Cancel it first to change it.', 409)
    a = HomeAssignment.objects.create(client=client, trainer=client.assigned_trainer, exercise=ex, sets=data['sets'], reps_per_set=data['reps_per_set'],
                                      note=data.get('note', '')[:200], due_on=data.get('due_on'))
    audit(user, 'home_workout.assigned', a, request, client=client.pk, exercise=ex.slug)
    notify(client.user, 'New home workout from your trainer', f'{ex.name}: {a.sets} x {a.reps_per_set}. Open Flexoryn Home to start.', 'workout', '/client/home-workout')
    return a


def cancel_assignment(user, pk, request=None):
    a = HomeAssignment.objects.select_related('client__assigned_trainer').filter(pk=pk).first()
    if a is None or a.trainer.user_id != user.pk:
        raise ServiceError('Assignment not found.', 404)
    a.is_active = False
    a.save(update_fields=['is_active', 'updated_at'])
    audit(user, 'home_workout.assignment_cancelled', a, request)
    return a


def assignments_for_client(client):
    return HomeAssignment.objects.filter(client=client, is_active=True, exercise__is_active=True).select_related('exercise', 'trainer__user').order_by('due_on', '-id')
