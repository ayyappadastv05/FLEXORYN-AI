from datetime import timedelta

import pytest
from django.utils import timezone

from apps.attendance import services
from apps.attendance.models import AttendanceEvent
from apps.audit.models import AuditLog
from apps.notifications.models import Notification

from .conftest import client_for
from .factories import give_membership

pytestmark = pytest.mark.django_db


@pytest.fixture
def member(client_user):
    give_membership(client_user)
    return client_user


def token(direction='in'):
    return services.make_token(services.default_gate(), direction)


def scan(c, t):
    return c.post('/api/attendance/scan/', {'token': t}, format='json')


def test_every_profile_gets_a_readable_unique_code(client_user, other_client_user, trainer_user, as_client):
    a, b = client_user.client_profile, other_client_user.client_profile
    assert a.member_code.startswith('FLX-M-') and b.member_code.startswith('FLX-M-') and a.member_code != b.member_code
    assert trainer_user.trainer_profile.trainer_code.startswith('FLX-T-')
    assert as_client.get('/api/me/').data['profile']['member_code'] == a.member_code


def test_active_member_checks_in_and_out_with_the_gate_qr(member, as_client):
    r = scan(as_client, token('in'))
    assert r.status_code == 200 and r.data['action'] == 'checked_in' and r.data['event']['status'] == 'open'
    assert as_client.get('/api/attendance/me/').data['inside']['status'] == 'open'
    r = scan(as_client, token('out'))
    assert r.data['action'] == 'checked_out' and r.data['event']['status'] == 'closed' and r.data['event']['checked_out_at']
    assert AttendanceEvent.objects.count() == 1 and AuditLog.objects.filter(action='attendance.check_in').exists()


def test_repeated_scans_never_create_a_second_open_session(member, as_client):
    scan(as_client, token('in'))
    r = scan(as_client, token('in'))
    assert r.status_code == 200 and r.data['action'] == 'already_inside'
    assert AttendanceEvent.objects.count() == 1


def test_database_refuses_two_open_sessions_even_if_the_service_is_bypassed(member):
    from django.db import IntegrityError, transaction
    m = member.client_profile
    AttendanceEvent.objects.create(member=m, checked_in_at=timezone.now())
    with pytest.raises(IntegrityError), transaction.atomic():
        AttendanceEvent.objects.create(member=m, checked_in_at=timezone.now())


def test_expired_and_tampered_qr_codes_are_rejected(member, as_client, monkeypatch):
    monkeypatch.setattr(services, 'QR_TTL_SECONDS', -1)           # every token is already too old
    r = scan(as_client, token('in'))
    assert r.status_code == 400 and 'expired' in r.data['detail'].lower()
    monkeypatch.undo()
    assert scan(as_client, token('in') + 'x').status_code == 400
    assert scan(as_client, 'not-a-token').status_code == 400
    assert AttendanceEvent.objects.count() == 0


def test_equipment_qr_tokens_cannot_be_used_to_check_in(member, as_client):
    from .factories import make_equipment
    eq = make_equipment()
    assert scan(as_client, eq.qr_token).status_code == 400


@pytest.mark.parametrize('kind', ['none', 'expired', 'cancelled'])
def test_members_without_an_active_membership_are_refused(client_user, as_client, kind):
    from apps.memberships.models import Membership
    if kind == 'expired':
        give_membership(client_user, days=10, start_offset=-40)
    if kind == 'cancelled':
        Membership.objects.filter(pk=give_membership(client_user).pk).update(status='cancelled')
    r = scan(as_client, token('in'))
    assert r.status_code == 403 and AttendanceEvent.objects.count() == 0


def test_only_members_can_scan_the_entrance_qr(as_trainer, as_maint, anon):
    for c in (as_trainer, as_maint):
        assert scan(c, token()).status_code == 403
    assert scan(anon, token()).status_code in (401, 403)


def test_checkout_without_checkin_is_an_error(member, as_client):
    assert as_client.post('/api/attendance/check-out/').status_code == 409


def test_stale_open_session_is_closed_without_inventing_a_duration(member, as_client):
    m = member.client_profile
    AttendanceEvent.objects.create(member=m, checked_in_at=timezone.now() - timedelta(hours=20))
    r = scan(as_client, token('in'))
    assert r.data['action'] == 'checked_in'
    old = AttendanceEvent.objects.order_by('checked_in_at').first()
    assert old.status == 'auto_closed' and old.minutes is None


def test_reception_can_check_a_member_in_by_code_and_it_is_audited(member, as_admin, as_client, admin_user):
    code = member.client_profile.member_code
    r = as_admin.post('/api/attendance/manual/', {'member_code': code.lower(), 'direction': 'in', 'note': 'Phone dead'}, format='json')
    assert r.status_code == 200 and r.data['event']['source'] == 'manual'
    assert AuditLog.objects.filter(action='attendance.check_in', actor=admin_user).exists()
    assert as_admin.post('/api/attendance/manual/', {'member_code': 'FLX-M-9999', 'direction': 'in'}, format='json').status_code == 404
    assert as_client.post('/api/attendance/manual/', {'member_code': code, 'direction': 'out'}, format='json').status_code == 403
    assert as_admin.post('/api/attendance/manual/', {'member_code': code, 'direction': 'out'}, format='json').data['action'] == 'checked_out'


def test_manual_check_in_still_validates_the_membership(client_user, as_admin):
    r = as_admin.post('/api/attendance/manual/', {'member_code': client_user.client_profile.member_code, 'direction': 'in'}, format='json')
    assert r.status_code == 403


def test_gate_screen_is_admin_only(as_admin, as_client, as_trainer):
    r = as_admin.get('/api/attendance/gate/')
    assert r.status_code == 200 and r.data['valid_seconds'] == 120 and r.data['in'] != r.data['out']
    assert as_admin.get('/api/attendance/gate/qr/in/').headers['Content-Type'] == 'image/png'
    for c in (as_client, as_trainer):
        assert c.get('/api/attendance/gate/').status_code == 403


def test_summary_counts_distinct_days_and_percentages(member, as_client):
    m = member.client_profile
    for d in (1, 2, 3):
        at = timezone.now() - timedelta(days=d)
        AttendanceEvent.objects.create(member=m, checked_in_at=at, checked_out_at=at + timedelta(minutes=60), status='closed')
    at = timezone.now() - timedelta(days=1, hours=5)       # second session on the same day is still one visit
    AttendanceEvent.objects.create(member=m, checked_in_at=at, checked_out_at=at + timedelta(minutes=30), status='closed')
    s = as_client.get('/api/attendance/me/').data['summary']
    assert s['visits'] == 3 and s['attendance_percent'] == 10 and s['current_streak'] == 3 and s['avg_minutes'] == 52 and s['inactive'] is False
    assert as_client.get('/api/attendance/me/?period=week').data['summary']['period_days'] == 7


def test_trainer_sees_only_assigned_clients_and_admin_sees_all(member, other_client_user, as_trainer, as_admin, as_client):
    assert as_trainer.get(f'/api/attendance/clients/{member.client_profile.pk}/').status_code == 200
    assert as_trainer.get(f'/api/attendance/clients/{other_client_user.client_profile.pk}/').status_code == 403
    assert as_admin.get(f'/api/attendance/clients/{other_client_user.client_profile.pk}/').status_code == 200
    assert as_client.get(f'/api/attendance/clients/{member.client_profile.pk}/').status_code == 403


def test_admin_summary_reconciles_with_raw_events(member, as_client, as_admin):
    scan(as_client, token('in'))
    other = AttendanceEvent.objects.create(member=member.client_profile, checked_in_at=timezone.now() - timedelta(days=2), checked_out_at=timezone.now() - timedelta(days=2) + timedelta(hours=1), status='closed')
    s = as_admin.get('/api/attendance/summary/').data
    raw = AttendanceEvent.objects.count()
    assert s['total_visits'] == raw == 2 and s['today'] == 1 and s['inside_now'] == 1 and sum(h['visits'] for h in s['by_hour']) == raw
    assert len(as_admin.get('/api/attendance/events/').data) == raw and other.pk


def test_inactive_members_are_listed_and_nudged_once_a_week(member, trainer_user, as_admin):
    s = as_admin.get('/api/attendance/summary/').data
    assert s['inactive_count'] == 1 and s['inactive'][0]['member_code'] == member.client_profile.member_code
    assert services.send_inactivity_nudges() == 1
    assert services.send_inactivity_nudges() == 0                 # same ISO week, deduplicated
    assert Notification.objects.filter(user=trainer_user, title__contains='has not visited').exists()
