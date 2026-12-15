"""Entrance attendance. A member's own scan of a short-lived gate QR checks them in or out; reception can do it by member code."""
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.accounts.models import ClientProfile
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.utils import today
from apps.memberships.services import membership_state
from apps.notifications.services import notify

from .models import AttendanceEvent, GymGate

QR_SALT = 'flexoryn.gate-qr'
QR_TTL_SECONDS = 120          # a photographed QR stops working after two minutes
STALE_OPEN_HOURS = 12         # a session left open this long is closed without inventing a duration
INACTIVE_DAYS = 14


# ---------- gate QR ---------------------------------------------------------------------------------------------------

def default_gate():
    gate, _ = GymGate.objects.get_or_create(name='Main entrance')
    return gate


def make_token(gate, direction):
    if direction not in ('in', 'out'):
        raise ServiceError('Direction must be in or out.')
    return signing.dumps({'g': gate.pk, 'd': direction}, salt=QR_SALT)


def read_token(token):
    try:
        data = signing.loads(token, salt=QR_SALT, max_age=QR_TTL_SECONDS)
    except signing.SignatureExpired:
        raise ServiceError('This QR code has expired. Scan the code currently shown at the entrance.', 400)
    except signing.BadSignature:
        raise ServiceError('This is not a valid entrance QR code.', 400)
    gate = GymGate.objects.filter(pk=data.get('g'), is_active=True).first()
    if gate is None or data.get('d') not in ('in', 'out'):
        raise ServiceError('This entrance is not active.', 400)
    return gate, data['d']


def checkin_url(token):
    return f'{settings.FRONTEND_BASE_URL}/checkin?t={token}'


# ---------- check in and out ------------------------------------------------------------------------------------------

def _close_stale(member):
    cutoff = timezone.now() - timedelta(hours=STALE_OPEN_HOURS)
    for e in AttendanceEvent.objects.filter(member=member, checked_out_at__isnull=True, checked_in_at__lt=cutoff):
        e.checked_out_at, e.status, e.out_source = e.checked_in_at, AttendanceEvent.Status.AUTO_CLOSED, 'manual'
        e.note = (e.note + ' Not checked out; closed automatically.').strip()
        e.save(update_fields=['checked_out_at', 'status', 'out_source', 'note', 'updated_at'])


def open_session(member):
    return AttendanceEvent.objects.filter(member=member, checked_out_at__isnull=True).first()


def check_in(member, gate=None, source=AttendanceEvent.Source.GATE_QR, by=None, note='', request=None):
    """Returns (event, created). A second scan while already inside returns the open session instead of creating another."""
    if not member.user.is_active:
        raise ServiceError('This account is disabled.', 403)
    state = membership_state(member)
    if state['state'] not in ('active', 'expiring'):
        reason = {'expired': 'Your membership has expired. Renew it to check in.', 'cancelled': 'Your membership was cancelled. Contact the front desk.',
                  'none': 'You do not have a membership yet. Choose a plan to check in.'}[state['state']]
        raise ServiceError(reason, 403)
    _close_stale(member)
    existing = open_session(member)
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            event = AttendanceEvent.objects.create(member=member, gate=gate, checked_in_at=timezone.now(), source=source, created_by=by, note=note[:200])
    except IntegrityError:                                       # lost a race with a parallel scan
        return open_session(member), False
    audit(by or member.user, 'attendance.check_in', event, request, member=member.member_code, source=source)
    return event, True


def check_out(member, source=AttendanceEvent.Source.GATE_QR, by=None, request=None):
    _close_stale(member)
    event = open_session(member)
    if event is None:
        raise ServiceError('You are not checked in.', 409)
    event.checked_out_at, event.status, event.out_source = timezone.now(), AttendanceEvent.Status.CLOSED, source
    event.save(update_fields=['checked_out_at', 'status', 'out_source', 'updated_at'])
    audit(by or member.user, 'attendance.check_out', event, request, member=member.member_code, source=source)
    return event


def scan(user, token, request=None):
    """A signed-in member scans the gate QR. The direction is inside the signed token, so the member cannot pick it."""
    member = getattr(user, 'client_profile', None)
    if member is None:
        raise ServiceError('Only members can check in with the entrance QR. Reception can check staff in manually.', 403)
    gate, direction = read_token(token)
    if direction == 'in':
        event, created = check_in(member, gate, request=request)
        return {'action': 'checked_in' if created else 'already_inside', 'event': event}
    return {'action': 'checked_out', 'event': check_out(member, request=request)}


def manual(admin_user, member_code, direction, note='', request=None):
    member = ClientProfile.objects.select_related('user').filter(member_code=(member_code or '').strip().upper()).first()
    if member is None:
        raise ServiceError('No member has that code.', 404)
    if direction == 'in':
        event, created = check_in(member, default_gate(), AttendanceEvent.Source.MANUAL, admin_user, note or 'Reception check-in', request)
        return {'action': 'checked_in' if created else 'already_inside', 'event': event}
    if direction == 'out':
        return {'action': 'checked_out', 'event': check_out(member, AttendanceEvent.Source.MANUAL, admin_user, request)}
    raise ServiceError('Direction must be in or out.')


# ---------- reading ---------------------------------------------------------------------------------------------------

def summary(member, days=30):
    """Visits are counted by distinct calendar day, so two sessions on one day are one visit."""
    since = today() - timedelta(days=days - 1)
    qs = AttendanceEvent.objects.filter(member=member, checked_in_at__date__gte=since)
    visit_days = sorted({timezone.localtime(e.checked_in_at).date() for e in qs})
    done = [e.minutes for e in qs if e.minutes is not None]
    last = AttendanceEvent.objects.filter(member=member).order_by('-checked_in_at').first()
    last_date = timezone.localtime(last.checked_in_at).date() if last else None
    streak, d = 0, today()
    if d not in visit_days:
        d -= timedelta(days=1)
    while d in visit_days:
        streak, d = streak + 1, d - timedelta(days=1)
    gap = (today() - last_date).days if last_date else None
    return {'period_days': days, 'period_start': since, 'visits': len(visit_days), 'attendance_percent': round(100 * len(visit_days) / days),
            'avg_minutes': round(sum(done) / len(done)) if done else None, 'current_streak': streak, 'last_visit': last.checked_in_at if last else None,
            'days_since_last_visit': gap, 'inactive': gap is None or gap >= INACTIVE_DAYS,
            'weekly': [{'week_start': s, 'visits': sum(1 for v in visit_days if s <= v < s + timedelta(days=7))} for s in [since + timedelta(days=7 * i) for i in range(days // 7)]]}


def gym_summary(days=14):
    now = timezone.now()
    start = today() - timedelta(days=days - 1)
    qs = AttendanceEvent.objects.filter(checked_in_at__date__gte=start)
    per_day = {r['d']: r['n'] for r in qs.annotate(d=TruncDate('checked_in_at')).values('d').annotate(n=Count('member', distinct=True)).values('d', 'n')}
    inside = AttendanceEvent.objects.filter(checked_out_at__isnull=True, checked_in_at__gte=now - timedelta(hours=STALE_OPEN_HOURS)).count()
    hours = [0] * 24
    for e in qs:
        hours[timezone.localtime(e.checked_in_at).hour] += 1
    active_ids = set(ClientProfile.objects.filter(memberships__status='active', memberships__end_date__gte=today()).values_list('pk', flat=True))
    seen = set(AttendanceEvent.objects.filter(checked_in_at__date__gte=today() - timedelta(days=INACTIVE_DAYS)).values_list('member_id', flat=True))
    quiet = ClientProfile.objects.filter(pk__in=active_ids - seen).select_related('user', 'assigned_trainer__user')
    return {'today': per_day.get(today(), 0), 'inside_now': inside, 'total_visits': qs.count(), 'unique_members': qs.values('member').distinct().count(),
            'by_day': [{'date': start + timedelta(days=i), 'members': per_day.get(start + timedelta(days=i), 0)} for i in range(days)],
            'by_hour': [{'hour': h, 'visits': n} for h, n in enumerate(hours)],
            'inactive': [{'id': c.pk, 'member_code': c.member_code, 'name': c.user.full_name, 'trainer': c.assigned_trainer.user.full_name if c.assigned_trainer else None} for c in quiet[:50]],
            'inactive_count': quiet.count(), 'inactive_days': INACTIVE_DAYS}


def send_inactivity_nudges():
    """Run daily. Tells an active member (and their trainer) after two weeks without a visit. One nudge per member per ISO week."""
    sent = 0
    wk = today().isocalendar()
    for c in ClientProfile.objects.select_related('user', 'assigned_trainer__user').filter(memberships__status='active', memberships__end_date__gte=today(), user__is_active=True).distinct():
        last = AttendanceEvent.objects.filter(member=c).order_by('-checked_in_at').first()
        if last and (today() - timezone.localtime(last.checked_in_at).date()).days < INACTIVE_DAYS:
            continue
        key = f'missed-sessions:{c.pk}:{wk[0]}-{wk[1]}'
        sent += len(notify(c.user, 'We have not seen you in a while', 'Your membership is active. Even a short session keeps the habit going.', 'membership', '/client/attendance', key))
        if c.assigned_trainer:
            notify(c.assigned_trainer.user, f'{c.user.full_name} has not visited recently', f'No gym visit recorded in the last {INACTIVE_DAYS} days.', 'workout', '/trainer/clients', key + ':t')
    return sent
