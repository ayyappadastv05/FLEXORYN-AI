import pytest
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import ClientProfile, User
from apps.audit.models import AuditLog

from .conftest import PASSWORD, client_for, make_user

pytestmark = pytest.mark.django_db


def test_register_creates_client_with_profile_and_tokens(anon, settings):
    settings.ALLOW_PASSWORD_REGISTER = True
    r = anon.post('/api/auth/register/', {'email': 'New@Example.com', 'password': PASSWORD, 'full_name': 'New Member',
                                          'goal': 'weight_loss', 'role': 'admin'}, format='json')
    assert r.status_code == 201
    assert r.data['user']['role'] == 'client'  # the role field is ignored, nobody can self-register as admin
    assert r.data['user']['email'] == 'new@example.com'
    assert 'access' in r.data and 'refresh' in r.data
    assert ClientProfile.objects.get(user__email='new@example.com').goal == 'weight_loss'


def test_register_rejects_weak_password_and_duplicates(anon, client_user, settings):
    settings.ALLOW_PASSWORD_REGISTER = True
    r = anon.post('/api/auth/register/', {'email': 'a@b.com', 'password': '12345678', 'full_name': 'Weak Pass'}, format='json')
    assert r.status_code == 400 and 'password' in r.data['errors']
    r = anon.post('/api/auth/register/', {'email': 'CLIENT@test.dev', 'password': PASSWORD, 'full_name': 'Dup'}, format='json')
    assert r.status_code == 400


def test_password_is_stored_hashed(client_user):
    raw = User.objects.get(pk=client_user.pk).password
    assert raw.startswith('pbkdf2_sha256$') and PASSWORD not in raw


def test_login_success_and_audit(anon, client_user):
    r = anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': PASSWORD, 'portal': 'client'}, format='json')
    assert r.status_code == 200 and r.data['user']['role'] == 'client'
    assert AuditLog.objects.filter(action='auth.login', actor=client_user).exists()


def test_login_wrong_password_and_unknown_email_share_one_message(anon, client_user):
    a = anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': 'nope-nope'}, format='json')
    b = anon.post('/api/auth/login/', {'email': 'ghost@test.dev', 'password': 'nope-nope'}, format='json')
    assert a.status_code == b.status_code == 401
    assert a.data['detail'] == b.data['detail']
    assert AuditLog.objects.filter(action='auth.login_failed').count() == 2


def test_login_wrong_portal_refused(anon, client_user):
    r = anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': PASSWORD, 'portal': 'admin'}, format='json')
    assert r.status_code == 403 and 'client portal' in r.data['detail']


def test_suspended_user_cannot_login_or_refresh(anon, client_user):
    login = anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': PASSWORD}, format='json').data
    client_user.is_active = False
    client_user.save()
    assert anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': PASSWORD}, format='json').status_code == 403
    assert anon.post('/api/auth/refresh/', {'refresh': login['refresh']}, format='json').status_code == 401
    assert client_for(client_user).get('/api/me/').status_code in (401, 403)


def test_refresh_rotates_and_logout_blacklists(anon, client_user):
    login = anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': PASSWORD}, format='json').data
    r = anon.post('/api/auth/refresh/', {'refresh': login['refresh']}, format='json')
    assert r.status_code == 200 and r.data['refresh'] != login['refresh']
    assert anon.post('/api/auth/refresh/', {'refresh': login['refresh']}, format='json').status_code == 401  # old one is blacklisted
    c = client_for(client_user)
    assert c.post('/api/auth/logout/', {'refresh': r.data['refresh']}, format='json').status_code == 204
    assert anon.post('/api/auth/refresh/', {'refresh': r.data['refresh']}, format='json').status_code == 401


def test_requests_without_token_are_rejected(anon):
    assert anon.get('/api/me/').status_code == 401
    assert anon.get('/api/notifications/').status_code == 401


def test_login_is_rate_limited(anon, client_user, monkeypatch):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, 'login', '3/min')
    codes = [anon.post('/api/auth/login/', {'email': 'x@y.com', 'password': 'bad-bad-bad'}, format='json').status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and 429 in codes[3:]


def test_me_and_profile_update(as_client, client_user):
    r = as_client.patch('/api/me/', {'full_name': 'Chitra K', 'profile': {'goal': 'endurance', 'height_cm': '165.5',
                                                                         'restriction_tags': ['knee'], 'assigned_trainer': None}}, format='json')
    assert r.status_code == 200
    client_user.client_profile.refresh_from_db()
    assert client_user.client_profile.goal == 'endurance'
    assert client_user.client_profile.restriction_tags == []  # only a trainer can set restrictions
    assert client_user.client_profile.assigned_trainer is not None  # clients cannot unassign themselves


def test_change_password(as_client, client_user, anon):
    assert as_client.post('/api/auth/change-password/', {'current_password': 'wrong', 'new_password': 'An0ther!Passw0rd'}, format='json').status_code == 400
    assert as_client.post('/api/auth/change-password/', {'current_password': PASSWORD, 'new_password': 'An0ther!Passw0rd'}, format='json').status_code == 200
    assert anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': 'An0ther!Passw0rd'}, format='json').status_code == 200


def test_admin_creates_staff_with_temporary_password(as_admin, anon):
    r = as_admin.post('/api/users/', {'email': 'newtrainer@test.dev', 'full_name': 'New Trainer', 'role': 'trainer',
                                      'profile': {'specialization': 'Yoga'}}, format='json')
    assert r.status_code == 201 and r.data['temporary_password'] and r.data['profile_data']['specialization'] == 'Yoga'
    login = anon.post('/api/auth/login/', {'email': 'newtrainer@test.dev', 'password': r.data['temporary_password'], 'portal': 'trainer'}, format='json')
    assert login.status_code == 200 and login.data['user']['must_change_password'] is True
    m = as_admin.post('/api/users/', {'email': 'newmaint@test.dev', 'full_name': 'New Maint', 'role': 'maintenance'}, format='json')
    assert m.status_code == 201 and m.data['profile_data']['employee_id'].startswith('MS-')


def test_only_admin_manages_users(as_client, as_trainer, as_maint, as_admin, admin_user):
    for c in (as_client, as_trainer, as_maint):
        assert c.get('/api/users/').status_code == 403
        assert c.post('/api/users/', {'email': 'x@y.com', 'full_name': 'X Y', 'role': 'admin'}, format='json').status_code == 403
    assert as_admin.get('/api/users/').status_code == 200
    r = as_admin.patch(f'/api/users/{admin_user.pk}/', {'is_active': False}, format='json')
    assert r.status_code == 400  # cannot suspend yourself
    r = as_admin.patch(f'/api/users/{admin_user.pk}/', {'role': 'client'}, format='json')
    assert r.status_code == 400


def test_trainer_sees_only_assigned_clients(as_trainer, as_admin, client_user, other_client_user):
    ids = [c['id'] for c in as_trainer.get('/api/clients/').data['results']]
    assert ids == [client_user.client_profile.pk]
    assert as_trainer.get(f'/api/clients/{other_client_user.client_profile.pk}/').status_code == 404
    assert len(as_admin.get('/api/clients/').data['results']) == 2


def test_trainer_can_set_restrictions_but_not_goal(as_trainer, client_user):
    pk = client_user.client_profile.pk
    r = as_trainer.patch(f'/api/clients/{pk}/', {'restriction_tags': ['Lower Back', 'knee'], 'trainer_notes': 'Avoid heavy squats'}, format='json')
    assert r.status_code == 200 and r.data['restriction_tags'] == ['knee', 'lower_back']
    assert as_trainer.patch(f'/api/clients/{pk}/', {'goal': 'endurance'}, format='json').status_code == 400


def test_client_roles_cannot_use_client_management(as_client, as_maint):
    assert as_client.get('/api/clients/').status_code == 403
    assert as_maint.get('/api/clients/').status_code == 403


def test_admin_assigns_trainer(as_admin, trainer2_user, client_user):
    pk = client_user.client_profile.pk
    r = as_admin.post(f'/api/clients/{pk}/assign-trainer/', {'trainer': trainer2_user.trainer_profile.pk}, format='json')
    assert r.status_code == 200 and r.data['assigned_trainer_name'] == 'Tom Trainer'
    from apps.notifications.models import Notification
    assert Notification.objects.filter(user=client_user, title='Trainer assigned').exists()
    assert as_admin.post(f'/api/clients/{pk}/assign-trainer/', {'trainer': 99999}, format='json').status_code == 400


def test_settings_and_audit_admin_only(as_admin, as_trainer):
    assert as_trainer.get('/api/admin/settings/').status_code == 403
    assert as_trainer.get('/api/admin/audit-logs/').status_code == 403
    r = as_admin.patch('/api/admin/settings/risk_high_threshold/', {'value': 70}, format='json')
    assert r.status_code == 200
    assert as_admin.patch('/api/admin/settings/risk_high_threshold/', {'value': 'high'}, format='json').status_code == 400
    assert as_admin.patch('/api/admin/settings/nonsense/', {'value': 1}, format='json').status_code == 400
    assert any(e['action'] == 'setting.changed' for e in as_admin.get('/api/admin/audit-logs/').data['results'])


def test_notifications_are_private_and_markable(as_client, as_trainer, client_user, trainer_user):
    from apps.notifications.services import notify
    notify(client_user, 'Hello', 'Welcome', 'system')
    notify(trainer_user, 'For trainer', 'Secret', 'system')
    items = as_client.get('/api/notifications/').data['results']
    assert [n['title'] for n in items] == ['Hello']
    assert as_client.get('/api/notifications/unread-count/').data['unread'] == 1
    assert as_client.post(f'/api/notifications/{items[0]["id"]}/read/').status_code == 200
    assert as_client.get('/api/notifications/unread-count/').data['unread'] == 0
    other = [n for n in as_trainer.get('/api/notifications/').data['results']][0]
    assert as_client.post(f'/api/notifications/{other["id"]}/read/').status_code == 404  # cannot touch someone else's


def test_broadcast_by_role(as_admin, as_client, client_user, trainer_user):
    r = as_admin.post('/api/admin/notifications/broadcast/', {'title': 'Holiday hours', 'message': 'Closed on Diwali', 'audience': 'client'}, format='json')
    assert r.status_code == 201 and r.data['sent'] == 1
    assert as_client.post('/api/admin/notifications/broadcast/', {'title': 'x', 'message': 'y', 'audience': 'all'}, format='json').status_code == 403


def test_health_endpoint(anon):
    assert anon.get('/api/health/').data == {'status': 'ok'}


def test_permission_matrix_admin_only(as_admin, as_client):
    assert as_admin.get('/api/admin/permission-matrix/').status_code == 200
    assert as_client.get('/api/admin/permission-matrix/').status_code == 403
