"""Workout plan rules: restriction safety, equipment availability, versioned revisions, and a rule-based draft builder."""
from django.db import transaction

from apps.accounts.models import LEVEL_RANK, Role
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.equipment.constants import AVAILABLE_STATUSES, LIMITED_STATUSES
from apps.equipment.models import Equipment
from apps.notifications.services import notify

from .models import Exercise, WorkoutExercise, WorkoutPlan, WorkoutPlanRevision

USABLE = AVAILABLE_STATUSES | LIMITED_STATUSES


def usable_equipment_types():
    """Equipment types that have at least one machine members can use right now."""
    return set(Equipment.objects.filter(status__in=USABLE).values_list('equipment_type', flat=True).distinct())


def exercise_available(exercise, usable_types=None):
    if not exercise.needs_equipment:
        return True
    return exercise.equipment_type in (usable_types if usable_types is not None else usable_equipment_types())


def restriction_conflicts(exercise, client):
    return sorted(set(exercise.stress_tags) & set(client.restriction_tags or []))


def check_exercise_for_client(exercise, client):
    conflicts = restriction_conflicts(exercise, client)
    if conflicts:
        raise ServiceError(f'{exercise.name} loads the {", ".join(c.replace("_", " ") for c in conflicts)}, which the trainer has marked as a restriction for this client.')


def snapshot(plan):
    return {'title': plan.title, 'goal': plan.goal, 'level': plan.level, 'status': plan.status, 'notes': plan.notes,
            'items': [{'day': i.day, 'order': i.order, 'exercise': i.exercise.name, 'exercise_id': i.exercise_id, 'sets': i.sets, 'reps': i.reps,
                       'weight_kg': str(i.weight_kg) if i.weight_kg is not None else None, 'rest_seconds': i.rest_seconds, 'notes': i.notes}
                      for i in plan.items.select_related('exercise')]}


def save_revision(plan, user, reason):
    WorkoutPlanRevision.objects.update_or_create(plan=plan, version=plan.version, defaults={'snapshot': snapshot(plan), 'reason': reason[:300], 'changed_by': user})


def bump_version(plan, user, reason):
    plan.version += 1
    plan.save(update_fields=['version', 'updated_at'])
    save_revision(plan, user, reason)


def can_manage_plan(user, plan):
    if user.role == Role.ADMIN:
        return True
    return user.role == Role.TRAINER and plan.client.assigned_trainer_id is not None and plan.client.assigned_trainer.user_id == user.pk


def create_plan(user, client, title, goal=None, level=None, notes='', start_date=None, end_date=None, items=(), ai_generated=False, request=None):
    trainer = client.assigned_trainer
    if user.role == Role.TRAINER and (trainer is None or trainer.user_id != user.pk):
        raise ServiceError('You can only create plans for your own clients.', 403)
    if user.role == Role.TRAINER:
        trainer = user.trainer_profile
    with transaction.atomic():
        plan = WorkoutPlan.objects.create(client=client, trainer=trainer, title=title, goal=goal or client.goal, level=level or client.experience_level,
                                          notes=notes, start_date=start_date, end_date=end_date, ai_generated=ai_generated)
        for n, it in enumerate(items, 1):
            add_item(plan, it['exercise'], it['day'], it.get('order', n), it.get('sets', 3), it.get('reps', '10'), it.get('weight_kg'), it.get('rest_seconds', 60), it.get('notes', ''), revise=False)
        save_revision(plan, user, 'Plan created' + (' from an AI-assisted draft' if ai_generated else ''))
    audit(user, 'plan.created', plan, request, client=client.pk, ai_generated=ai_generated)
    return plan


def add_item(plan, exercise, day, order=1, sets=3, reps='10', weight_kg=None, rest_seconds=60, notes='', revise=True, user=None):
    if not exercise.is_active:
        raise ServiceError('That exercise is no longer in the library.')
    check_exercise_for_client(exercise, plan.client)
    item = WorkoutExercise.objects.create(plan=plan, exercise=exercise, day=day, order=order, sets=sets, reps=reps, weight_kg=weight_kg, rest_seconds=rest_seconds, notes=notes)
    if revise and plan.status != WorkoutPlan.Status.DRAFT:
        bump_version(plan, user, f'Added {exercise.name} on day {day}')
    return item


def change_plan(plan, user, reason, request=None):
    """Call after trainer edits to an active plan: keeps an audit trail and an immutable revision."""
    if plan.status == WorkoutPlan.Status.ACTIVE:
        bump_version(plan, user, reason)
        notify(plan.client.user, 'Your workout plan was updated', f'{plan.title}: {reason}', 'workout', '/client/workouts')
    audit(user, 'plan.changed', plan, request, reason=reason, version=plan.version)


def activate_plan(user, plan, request=None):
    if plan.status == WorkoutPlan.Status.ACTIVE:
        raise ServiceError('This plan is already active.')
    if not plan.items.exists():
        raise ServiceError('Add at least one exercise before activating the plan.')
    with transaction.atomic():
        # one active plan per client: the previous one is archived, not deleted
        for old in WorkoutPlan.objects.filter(client=plan.client, status='active').exclude(pk=plan.pk):
            old.status = WorkoutPlan.Status.ARCHIVED
            old.save(update_fields=['status', 'updated_at'])
        plan.status = WorkoutPlan.Status.ACTIVE
        plan.save(update_fields=['status', 'updated_at'])
        save_revision(plan, user, 'Plan activated')
    notify(plan.client.user, 'New workout plan', f'Your trainer activated "{plan.title}".', 'workout', '/client/workouts')
    audit(user, 'plan.activated', plan, request)
    return plan


# ---------- rule-based draft builder -------------------------------------------------------------------------------------

SPLITS = {
    1: [['chest', 'back', 'legs', 'shoulders', 'core']],
    2: [['chest', 'back', 'legs', 'core'], ['legs', 'shoulders', 'biceps', 'triceps', 'core']],
    3: [['chest', 'back', 'legs', 'core'], ['shoulders', 'legs', 'biceps', 'triceps'], ['full_body', 'back', 'chest', 'core']],
    4: [['chest', 'triceps', 'shoulders'], ['legs', 'glutes', 'core'], ['back', 'biceps', 'core'], ['legs', 'shoulders', 'chest']],
    5: [['chest', 'triceps'], ['back', 'biceps'], ['legs', 'glutes'], ['shoulders', 'core'], ['full_body', 'cardio', 'core']],
    6: [['chest', 'triceps'], ['back', 'biceps'], ['legs', 'glutes'], ['shoulders', 'core'], ['chest', 'back'], ['legs', 'cardio']],
}
SCHEME = {  # goal -> (sets, reps, rest seconds)
    'weight_loss': (3, '12-15', 45), 'muscle_building': (4, '8-12', 75), 'strength': (5, '4-6', 120), 'endurance': (3, '15-20', 30), 'general_fitness': (3, '10-12', 60)}
# A training day should be worth the trip: 6 to 9 exercises. Fewer days a week means a fuller day.
EXERCISES_PER_DAY = {1: 9, 2: 9, 3: 8, 4: 7, 5: 7, 6: 6}
MIN_PER_DAY, MAX_PER_DAY = 6, 9
SUPPORT_GROUPS = ['core', 'cardio', 'full_body', 'glutes', 'shoulders', 'back', 'chest', 'legs', 'biceps', 'triceps']  # used to top a day up when its own muscles run out


def _is_compound(e):
    return 'compound' in (e.description or '').lower()


def _day_exercises(groups, pool, goal, target, used_overall):
    """Round-robin through the day's muscle groups so no single muscle takes the whole day, never repeating a movement within a day."""
    ranked = {}
    for g in dict.fromkeys(groups):
        cands = [e for e in pool if e.muscle_group == g]
        cands.sort(key=lambda e: (e.pk in used_overall, goal not in e.goal_tags, not _is_compound(e), e.name))
        ranked[g] = cands
    chosen = []
    while len(chosen) < target and any(ranked.values()):
        for g in list(ranked):
            if len(chosen) >= target:
                break
            if ranked[g]:
                chosen.append(ranked[g].pop(0))
    if len(chosen) < MIN_PER_DAY:  # the day's own muscles ran out (restrictions, level, machines out of use): borrow from supporting groups
        have = {e.pk for e in chosen}
        for g in SUPPORT_GROUPS:
            for e in sorted((e for e in pool if e.muscle_group == g and e.pk not in have), key=lambda e: (e.pk in used_overall, goal not in e.goal_tags, e.name)):
                if len(chosen) >= MIN_PER_DAY:
                    break
                chosen.append(e); have.add(e.pk)
    return chosen


def build_draft(client, days_per_week=3):
    """Pick 6 to 9 exercises per day from the library for the client's goal and level, skipping anything restricted or without a usable machine.
    Deterministic and rule-based. The result is a DRAFT for the trainer to review, edit and activate."""
    if days_per_week not in SPLITS:
        raise ServiceError('Choose between 1 and 6 training days per week.')
    usable = usable_equipment_types()
    rank = LEVEL_RANK[client.experience_level]
    pool = [e for e in Exercise.objects.filter(is_active=True).order_by('name')
            if LEVEL_RANK[e.difficulty] <= rank and exercise_available(e, usable) and not restriction_conflicts(e, client)]
    if not pool:
        raise ServiceError('No suitable exercises are available for this client right now. Check restrictions and equipment status.')
    sets, reps, rest = SCHEME[client.goal]
    if client.experience_level == 'beginner':
        sets = min(sets, 3)
    target = min(MAX_PER_DAY, max(MIN_PER_DAY, EXERCISES_PER_DAY[days_per_week]))
    cardio_goal = client.goal in ('weight_loss', 'endurance')
    items, used_overall = [], set()
    for day, groups in enumerate(SPLITS[days_per_week], 1):
        chosen = _day_exercises(groups, pool, client.goal, target - (1 if cardio_goal else 0), used_overall)
        if cardio_goal and not any(e.muscle_group == 'cardio' for e in chosen):
            cardio = [e for e in pool if e.muscle_group == 'cardio']
            if cardio:
                chosen.append(cardio[(day - 1) % len(cardio)])
        # heavy compound lifts first, then isolation work, then core, with cardio last
        chosen.sort(key=lambda e: (e.muscle_group == 'cardio', e.muscle_group == 'core', not _is_compound(e)))
        main = 0
        for order, ex in enumerate(chosen, 1):
            used_overall.add(ex.pk)
            if ex.muscle_group == 'cardio':
                items.append({'exercise': ex, 'day': day, 'order': order, 'sets': 1, 'reps': '15-20 min' if cardio_goal else '10 min', 'rest_seconds': 0, 'notes': 'Finisher'})
                continue
            if _is_compound(ex) and ex.muscle_group != 'core' and main < 3:
                main += 1  # the first heavy lifts keep the full goal scheme
                items.append({'exercise': ex, 'day': day, 'order': order, 'sets': sets, 'reps': reps, 'rest_seconds': rest, 'notes': ''})
            else:  # accessory work: one set fewer so a longer day stays manageable
                items.append({'exercise': ex, 'day': day, 'order': order, 'sets': max(2, sets - 1), 'reps': reps if client.goal in ('endurance', 'weight_loss') else '10-15', 'rest_seconds': min(rest, 60), 'notes': ''})
    return items
