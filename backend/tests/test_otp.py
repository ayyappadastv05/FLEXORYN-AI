"""Email-code sign in and sign up, demo sign-in, and the rules around them. (There is no phone / text-message sign-in.)"""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts import otp_delivery
from apps.accounts.contact import mask, normalize_email, normalize_phone
from apps.accounts.models import ClientProfile, OneTimeCode, User
from apps.audit.models import AuditLog

from .conftest import PASSWORD, client_for, make_user

pytestmark = pytest.mark.django_db

REQ = '/api/auth/otp/request/'
VER = '/api/auth/otp/verify/'
REG_REQ = '/api/auth/otp/register/request/'
REG = '/api/auth/otp/register/'


@pytest.fixture
def phone_user(client_user):
    client_user.phone = '+919876543210'
    client_user.save()
    return client_user


def details(**over):
    d = {'full_name': 'Nila Raman', 'email': 'nila@example.com', 'phone': '98765 11111', 'goal': 'strength'}
    d.update(over)
    return d


# ------------------------------------------------------------------------------------------------ phone and email handling
@pytest.mark.parametrize('raw,expected', [('98765 43210', '+919876543210'), ('+91 98765-43210', '+919876543210'), ('09876543210', '+919876543210'),
                                          ('919876543210', '+919876543210'), ('(+44) 7700 900123', '+447700900123'), ('12345', None), ('5876543210', None),
                                          ('abc', None), ('', None), ('98765 4321x', None)])
def test_phone_normalisation(raw, expected):
    assert normalize_phone(raw) == expected


def test_email_normalising_and_masking():
    assert normalize_email(' Client@Test.DEV ') == 'client@test.dev'
    assert normalize_email('nonsense') is None and normalize_email('a@b') is None and normalize_email('') is None
    assert '@' in mask('client@test.dev') and 'client' not in mask('client@test.dev')


# ------------------------------------------------------------------------------------------------ sign in
def test_email_code_signs_in_and_marks_email_verified(anon, client_user, sent):
    r = anon.post(REQ, {'identifier': 'Client@Test.dev'}, format='json')
    assert r.status_code == 200 and r.data['sent'] and r.data['channel'] == 'email' and 'demo_code' not in r.data
    assert len(sent) == 1 and sent[0]['to'] == 'client@test.dev' and len(sent[0]['code']) == 6
    assert OneTimeCode.objects.get().code_hash != sent[0]['code']   # only a hash is stored
    v = anon.post(VER, {'identifier': 'client@test.dev', 'code': sent[0]['code'], 'portal': 'client'}, format='json')
    assert v.status_code == 200 and v.data['user']['role'] == 'client' and 'access' in v.data and 'refresh' in v.data
    client_user.refresh_from_db()
    assert client_user.email_verified
    assert AuditLog.objects.filter(action='auth.login_otp', actor=client_user).exists()
    assert client_for(client_user).get('/api/me/').status_code == 200


@pytest.mark.parametrize('typed', ['98765 43210', '+91 9876543210', '09876543210'])
def test_a_phone_number_is_not_a_sign_in_name(anon, phone_user, sent, typed):
    r = anon.post(REQ, {'identifier': typed}, format='json')
    assert r.status_code == 400 and 'email' in r.data['errors']['identifier'].lower()
    assert sent == [] and OneTimeCode.objects.count() == 0


def test_every_role_can_sign_in_with_a_code(anon, admin_user, trainer_user, maint_user, client_user, sent):
    for email, role in (('admin@test.dev', 'admin'), ('trainer@test.dev', 'trainer'), ('maint@test.dev', 'maintenance'), ('client@test.dev', 'client')):
        anon.post(REQ, {'identifier': email}, format='json')
        v = anon.post(VER, {'identifier': email, 'code': sent[-1]['code'], 'portal': role}, format='json')
        assert v.status_code == 200 and v.data['user']['role'] == role


def test_unknown_account_gets_the_same_answer_and_no_code(anon, client_user, sent):
    known = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    unknown = anon.post(REQ, {'identifier': 'ghost@test.dev'}, format='json')
    assert known.status_code == unknown.status_code == 200
    assert set(known.data) == set(unknown.data) and len(sent) == 1
    assert OneTimeCode.objects.count() == 1


def test_bad_identifier_is_a_clear_error(anon):
    r = anon.post(REQ, {'identifier': 'not an email'}, format='json')
    assert r.status_code == 400 and 'identifier' in r.data['errors']
    assert anon.post(REQ, {}, format='json').status_code == 400


def test_wrong_code_is_refused_and_five_wrong_tries_kill_the_code(anon, client_user, sent):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    good = sent[0]['code']
    bad = '000000' if good != '000000' else '111111'
    for _ in range(5):
        assert anon.post(VER, {'identifier': 'client@test.dev', 'code': bad}, format='json').status_code == 401
    assert anon.post(VER, {'identifier': 'client@test.dev', 'code': good}, format='json').status_code == 401   # too late, ask for a new one


def test_a_code_works_once(anon, client_user, sent):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    body = {'identifier': 'client@test.dev', 'code': sent[0]['code']}
    assert anon.post(VER, body, format='json').status_code == 200
    assert anon.post(VER, body, format='json').status_code == 401


def test_expired_code_is_refused(anon, client_user, sent):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    OneTimeCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert anon.post(VER, {'identifier': 'client@test.dev', 'code': sent[0]['code']}, format='json').status_code == 401


def test_junk_codes_are_refused_without_errors(anon, client_user, sent):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    for junk in ('', '12', 'abcdef', '1234567', ' ', '١٢٣٤٥٦'):
        assert anon.post(VER, {'identifier': 'client@test.dev', 'code': junk}, format='json').status_code in (400, 401)


def test_a_new_request_cancels_the_old_code(anon, client_user, sent, settings):
    settings.OTP_RESEND_SECONDS = 0
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    first, second = sent[0]['code'], sent[1]['code']
    if first != second:
        assert anon.post(VER, {'identifier': 'client@test.dev', 'code': first}, format='json').status_code == 401
    assert anon.post(VER, {'identifier': 'client@test.dev', 'code': second}, format='json').status_code == 200


def test_resend_cooldown_and_hourly_cap(anon, client_user, sent, settings):
    assert anon.post(REQ, {'identifier': 'client@test.dev'}, format='json').status_code == 200
    again = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert again.status_code == 429 and 'seconds' in again.data['detail']
    settings.OTP_RESEND_SECONDS = 0
    codes = [anon.post(REQ, {'identifier': 'client@test.dev'}, format='json').status_code for _ in range(7)]
    assert codes.count(429) >= 1   # six per hour, then it stops


def test_finishing_sign_in_clears_the_cooldown(anon, client_user, sent):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    anon.post(VER, {'identifier': 'client@test.dev', 'code': sent[0]['code']}, format='json')
    assert anon.post(REQ, {'identifier': 'client@test.dev'}, format='json').status_code == 200


def test_wrong_portal_is_refused_after_the_code_is_proved(anon, client_user, sent):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    v = anon.post(VER, {'identifier': 'client@test.dev', 'code': sent[0]['code'], 'portal': 'admin'}, format='json')
    assert v.status_code == 403 and 'client account' in v.data['detail'] and 'access' not in v.data


def test_suspended_account_gets_no_code_and_cannot_sign_in(anon, client_user, sent):
    client_user.is_active = False
    client_user.save()
    assert anon.post(REQ, {'identifier': 'client@test.dev'}, format='json').status_code == 200
    assert sent == []
    OneTimeCode.objects.create(channel='email', destination='client@test.dev', purpose='login', code_hash='x', expires_at=timezone.now() + timedelta(minutes=5))
    assert anon.post(VER, {'identifier': 'client@test.dev', 'code': '123456'}, format='json').status_code == 401


def test_delivery_failure_is_a_503_and_leaves_no_code_behind(anon, client_user, monkeypatch):
    def boom(*a, **k):
        raise otp_delivery.OtpDeliveryError('The email could not be sent.')
    monkeypatch.setattr('apps.accounts.otp.otp_delivery.send_email', boom)
    r = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert r.status_code == 503 and OneTimeCode.objects.count() == 0


def test_email_really_goes_through_the_mail_backend(anon, client_user, mailoutbox):
    anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert len(mailoutbox) == 1 and mailoutbox[0].to == ['client@test.dev']
    code = mailoutbox[0].subject.split()[-1]
    assert code.isdigit() and len(code) == 6 and 'expires in 5 minutes' in mailoutbox[0].body


def test_code_login_is_rate_limited_per_ip(anon, client_user, monkeypatch):
    from rest_framework.throttling import ScopedRateThrottle
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, 'otp', '3/min')
    codes = [anon.post(VER, {'identifier': 'client@test.dev', 'code': '000000'}, format='json').status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and 429 in codes[3:]


# ------------------------------------------------------------------------------------------------ sign up
def test_register_with_email_code_creates_a_client(anon, sent):
    r = anon.post(REG_REQ, details(), format='json')
    assert r.status_code == 200 and r.data['channel'] == 'email' and sent[0]['to'] == 'nila@example.com' and sent[0]['purpose'] == 'register'
    assert User.objects.filter(email='nila@example.com').count() == 0   # nothing is created before the code is right
    v = anon.post(REG, {**details(), 'code': sent[0]['code']}, format='json')
    assert v.status_code == 201 and v.data['user']['role'] == 'client' and 'access' in v.data
    u = User.objects.get(email='nila@example.com')
    assert u.phone == '+919876511111' and u.email_verified and not u.has_usable_password()
    assert ClientProfile.objects.get(user=u).goal == 'strength'
    assert AuditLog.objects.filter(action='auth.register_otp', actor=u).exists()


def test_register_needs_only_a_name_and_an_email(anon, sent):
    body = {'full_name': 'Kavin Raj', 'email': 'kavin@example.com'}
    r = anon.post(REG_REQ, body, format='json')
    assert r.status_code == 200 and sent[0]['to'] == 'kavin@example.com'
    v = anon.post(REG, {**body, 'code': sent[0]['code']}, format='json')
    assert v.status_code == 201
    u = User.objects.get(email='kavin@example.com')
    assert u.phone == '' and u.email_verified


def test_a_code_for_one_contact_cannot_register_another(anon, sent):
    anon.post(REG_REQ, details(), format='json')
    v = anon.post(REG, {**details(email='other@example.com'), 'code': sent[0]['code']}, format='json')
    assert v.status_code == 401 and not User.objects.filter(email='other@example.com').exists()


def test_register_wrong_code_creates_nothing(anon, sent):
    anon.post(REG_REQ, details(), format='json')
    assert anon.post(REG, {**details(), 'code': '000000' if sent[0]['code'] != '000000' else '111111'}, format='json').status_code == 401
    assert not User.objects.filter(email='nila@example.com').exists()


def test_register_refuses_taken_email_or_phone(anon, client_user, phone_user, sent):
    r = anon.post(REG_REQ, details(email='CLIENT@test.dev'), format='json')
    assert r.status_code == 400 and 'email' in r.data['errors']
    r = anon.post(REG_REQ, details(phone='98765-43210'), format='json')
    assert r.status_code == 400 and 'phone' in r.data['errors']
    assert sent == []


def test_register_checks_every_field(anon):
    for bad in (details(full_name='A'), details(email='nope'), details(email=''), details(phone='123')):
        assert anon.post(REG_REQ, bad, format='json').status_code == 400


def test_register_cannot_pick_a_role(anon, sent):
    anon.post(REG_REQ, details(role='admin'), format='json')
    v = anon.post(REG, {**details(role='admin'), 'code': sent[0]['code']}, format='json')
    assert v.status_code == 201 and v.data['user']['role'] == 'client'


def test_a_code_only_account_can_sign_in_by_code_but_not_by_password(anon, sent):
    anon.post(REG_REQ, details(), format='json')
    anon.post(REG, {**details(), 'code': sent[0]['code']}, format='json')
    assert anon.post('/api/auth/login/', {'email': 'nila@example.com', 'password': ''}, format='json').status_code in (400, 401)
    assert anon.post('/api/auth/login/', {'email': 'nila@example.com', 'password': 'anything-at-all'}, format='json').status_code == 401
    anon.post(REQ, {'identifier': 'nila@example.com'}, format='json')
    assert anon.post(VER, {'identifier': 'nila@example.com', 'code': sent[-1]['code'], 'portal': 'client'}, format='json').status_code == 200


def test_code_only_account_can_set_a_first_password(anon, sent):
    anon.post(REG_REQ, details(), format='json')
    tokens = anon.post(REG, {**details(), 'code': sent[0]['code']}, format='json').data
    c = client_for(User.objects.get(email='nila@example.com'))
    assert c.get('/api/me/').data['has_password'] is False
    assert c.post('/api/auth/change-password/', {'new_password': '123'}, format='json').status_code == 400
    assert c.post('/api/auth/change-password/', {'new_password': 'An0ther!Passw0rd'}, format='json').status_code == 200
    assert anon.post('/api/auth/login/', {'email': 'nila@example.com', 'password': 'An0ther!Passw0rd'}, format='json').status_code == 200
    # once a password exists, changing it needs the current one again
    assert c.post('/api/auth/change-password/', {'new_password': 'Third!Passw0rd9'}, format='json').status_code == 400
    assert tokens['access']


def test_old_password_signup_is_closed_by_default(anon, settings):
    body = {'email': 'x@example.com', 'password': PASSWORD, 'full_name': 'Old Way'}
    assert anon.post('/api/auth/register/', body, format='json').status_code == 403
    assert not User.objects.filter(email='x@example.com').exists()
    settings.ALLOW_PASSWORD_REGISTER = True
    assert anon.post('/api/auth/register/', body, format='json').status_code == 201


# ------------------------------------------------------------------------------------------------ phone numbers on accounts
def test_profile_phone_is_normalised_and_unique(as_client, client_user, other_client_user):
    other_client_user.phone = '+919000000009'
    other_client_user.save()
    assert as_client.patch('/api/me/', {'phone': '90000 00009'}, format='json').status_code == 400   # someone else has it
    assert as_client.patch('/api/me/', {'phone': 'abc'}, format='json').status_code == 400
    r = as_client.patch('/api/me/', {'phone': '98765 43210'}, format='json')
    assert r.status_code == 200 and r.data['phone'] == '+919876543210' and 'phone_verified' not in r.data
    assert as_client.patch('/api/me/', {'phone': ''}, format='json').status_code == 200


def test_admin_creating_staff_cannot_reuse_a_phone(as_admin, phone_user):
    r = as_admin.post('/api/users/', {'email': 'nt@test.dev', 'full_name': 'New Trainer', 'role': 'trainer', 'phone': '9876543210', 'profile': {}}, format='json')
    assert r.status_code == 400 and 'phone' in r.data['errors']
    r = as_admin.post('/api/users/', {'email': 'nt@test.dev', 'full_name': 'New Trainer', 'role': 'trainer', 'phone': '9876500000', 'profile': {}}, format='json')
    assert r.status_code == 201 and r.data['phone'] == '+919876500000'


def test_staff_sign_in_by_email_code_even_with_a_phone_on_file(anon, trainer_user, sent):
    trainer_user.phone = '+919123456789'
    trainer_user.save()
    anon.post(REQ, {'identifier': 'trainer@test.dev'}, format='json')
    v = anon.post(VER, {'identifier': 'trainer@test.dev', 'code': sent[0]['code'], 'portal': 'trainer'}, format='json')
    assert v.status_code == 200 and v.data['user']['role'] == 'trainer'


# ------------------------------------------------------------------------------------------------ demo mode
def test_demo_mode_is_off_by_default_and_leaks_nothing(anon, client_user, sent):
    cfg = anon.get('/api/auth/config/').data
    assert cfg['demo_mode'] is False and 'demo_accounts' not in cfg and cfg['password_login'] is True and cfg['otp']['length'] == 6
    assert anon.post('/api/auth/demo-login/', {'role': 'client'}, format='json').status_code == 404
    assert 'demo_code' not in anon.post(REQ, {'identifier': 'client@test.dev'}, format='json').data


def test_demo_mode_signs_in_every_role_and_shows_the_code(anon, settings, admin_user, trainer_user, maint_user, client_user, sent):
    settings.DEMO_MODE = True
    settings.DEMO_ACCOUNTS = {'client': 'client@test.dev', 'trainer': 'trainer@test.dev', 'maintenance': 'maint@test.dev', 'admin': 'admin@test.dev'}
    cfg = anon.get('/api/auth/config/').data
    assert cfg['demo_mode'] and {a['role'] for a in cfg['demo_accounts']} == {'client', 'trainer', 'maintenance', 'admin'}
    assert all(a['email'] for a in cfg['demo_accounts']) and 'FitNexa@' not in str(cfg)
    for role in ('client', 'trainer', 'maintenance', 'admin'):
        r = anon.post('/api/auth/demo-login/', {'role': role}, format='json')
        assert r.status_code == 200 and r.data['user']['role'] == role and client_for(User.objects.get(pk=r.data['user']['id'])).get('/api/me/').status_code == 200
    assert AuditLog.objects.filter(action='auth.demo_login').count() == 4
    r = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert r.status_code == 200 and len(r.data['demo_code']) == 6 and r.data['demo_code'].isdigit()
    assert sent == []  # Demo mode must not require or attempt SMTP delivery.


def _demo_server(settings, live=True):
    settings.DEMO_MODE = True
    settings.EMAIL_IS_CONFIGURED = live   # is_live() reads this


def test_demo_account_code_is_shown_on_screen_and_no_email_is_attempted(anon, settings, client_user, sent):
    _demo_server(settings)
    client_user.email = 'arjun@fitnexa.demo'
    client_user.save()
    r = anon.post(REQ, {'identifier': 'arjun@fitnexa.demo'}, format='json')
    assert r.status_code == 200 and len(r.data['demo_code']) == 6 and r.data['live'] is False and sent == []
    v = anon.post(VER, {'identifier': 'arjun@fitnexa.demo', 'code': r.data['demo_code']}, format='json')
    assert v.status_code == 200   # the code on screen really works


def test_real_email_is_sent_and_nothing_is_shown_when_email_works_even_in_demo_mode(anon, settings, client_user, sent):
    _demo_server(settings)
    r = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert r.status_code == 200 and 'demo_code' not in r.data and r.data['live'] is True and len(sent) == 1   # no account takeover through the screen


def test_demo_server_falls_back_to_the_screen_when_email_cannot_be_sent(anon, settings, client_user, monkeypatch):
    _demo_server(settings)

    def boom(*a, **k):
        raise otp_delivery.OtpDeliveryError('The email could not be sent.')
    monkeypatch.setattr(otp_delivery, 'send_email', boom)
    r = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert r.status_code == 200 and len(r.data['demo_code']) == 6 and r.data['live'] is False
    assert anon.post(VER, {'identifier': 'client@test.dev', 'code': r.data['demo_code']}, format='json').status_code == 200
    # sign-up works the same way, so a blocked mail port never stops registration on a demo server
    rr = anon.post(REG_REQ, details(), format='json')
    assert rr.status_code == 200 and len(rr.data['demo_code']) == 6
    assert anon.post(REG, {**details(), 'code': rr.data['demo_code']}, format='json').status_code == 201


def test_live_server_still_answers_503_and_shows_nothing_when_email_fails(anon, settings, client_user, monkeypatch):
    settings.DEMO_MODE = False
    settings.EMAIL_IS_CONFIGURED = True

    def boom(*a, **k):
        raise otp_delivery.OtpDeliveryError('The email could not be sent.')
    monkeypatch.setattr(otp_delivery, 'send_email', boom)
    r = anon.post(REQ, {'identifier': 'client@test.dev'}, format='json')
    assert r.status_code == 503 and 'demo_code' not in r.data and OneTimeCode.objects.count() == 0


def test_unknown_email_gets_the_same_answer_and_no_code_even_in_demo_mode(anon, settings, client_user):
    _demo_server(settings)
    r = anon.post(REQ, {'identifier': 'nobody@example.com'}, format='json')
    assert r.status_code == 200 and r.data['sent'] and 'demo_code' not in r.data and OneTimeCode.objects.count() == 0


def test_demo_login_needs_a_known_role_and_loaded_data(anon, settings):
    settings.DEMO_MODE = True
    assert anon.post('/api/auth/demo-login/', {'role': 'boss'}, format='json').status_code == 400
    assert anon.post('/api/auth/demo-login/', {'role': 'client'}, format='json').status_code == 400   # demo users not in this database


def test_demo_login_ignores_a_suspended_demo_account(anon, settings, client_user):
    settings.DEMO_MODE = True
    settings.DEMO_ACCOUNTS = {'client': 'client@test.dev'}
    client_user.is_active = False
    client_user.save()
    assert anon.post('/api/auth/demo-login/', {'role': 'client'}, format='json').status_code == 400


# ------------------------------------------------------------------------------------------------ junk input never causes a server error
JUNK = [None, [], {}, 'text', 123, {'identifier': None}, {'identifier': []}, {'identifier': {'a': 1}}, {'identifier': 'x' * 5000}, {'identifier': '\u0000'},
        {'identifier': 'a@b.com', 'code': None}, {'identifier': 'a@b.com', 'code': {'x': 1}}, {'identifier': 'a@b.com', 'code': 'x' * 500, 'portal': 'nope'},
        {'full_name': [], 'email': 5, 'phone': {}}, {'full_name': 'A' * 400, 'email': 'a@b.com', 'phone': '9' * 40},
        {'role': {'x': 1}}, {'role': 'client', 'extra': 'ignored'}]


@pytest.mark.parametrize('url', [REQ, VER, REG_REQ, REG, '/api/auth/demo-login/'])
@pytest.mark.parametrize('body', JUNK)
def test_junk_bodies_never_cause_a_server_error(anon, url, body, settings):
    settings.DEMO_MODE = True
    r = anon.post(url, body, format='json')
    assert r.status_code < 500, (url, body, r.status_code)


def test_wrong_http_methods_and_content_types_are_refused_cleanly(anon):
    for url in (REQ, VER, REG_REQ, REG, '/api/auth/demo-login/'):
        assert anon.get(url).status_code == 405
    assert anon.post(REQ, 'identifier=a@b.com', content_type='application/x-www-form-urlencoded').status_code < 500
    assert anon.post(REQ, '{broken', content_type='application/json').status_code == 400
