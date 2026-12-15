"""Email one-time codes through a real SMTP conversation (a local fake server), including login, STARTTLS and implicit SSL."""
import io
import logging
import os
import re
import ssl
import subprocess
import sys
from pathlib import Path

import pytest
from django.core import checks
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts import otp_delivery
from apps.accounts.models import OneTimeCode

from .fake_smtp import FakeSMTP

pytestmark = pytest.mark.django_db
BACKEND = Path(__file__).resolve().parents[1]
USER, PW = 'gym@flexoryn.test', 'app-pass-1234'


@pytest.fixture
def smtp_settings(settings):
    settings.EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    settings.EMAIL_IS_SMTP = True
    settings.EMAIL_HOST, settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD = '127.0.0.1', USER, PW
    settings.EMAIL_USE_TLS = settings.EMAIL_USE_SSL = False
    settings.EMAIL_TIMEOUT = 5
    settings.DEFAULT_FROM_EMAIL = f'Flexoryn AI <{USER}>'
    settings.EMAIL_REPLY_TO = ''
    return settings


def cert(tmp_path):
    key, crt = tmp_path / 'k.pem', tmp_path / 'c.pem'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(key), '-out', str(crt), '-days', '2', '-subj', '/CN=127.0.0.1',
                    '-addext', 'subjectAltName=IP:127.0.0.1'], check=True, capture_output=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(crt), str(key))
    return ctx, crt


def code_in(message):
    return re.search(r'\b(\d{6})\b', message.get_body(('plain',)).get_content()).group(1)


def test_login_code_travels_over_smtp_and_signs_the_member_in(smtp_settings, client_user, anon):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
        assert r.status_code == 200, r.data
        assert len(srv.messages) == 1
        got = srv.messages[0]
        assert got['from'] == USER and got['to'] == [client_user.email]
        msg = got['message']
        assert msg['Subject'].startswith('Your Flexoryn AI code:')
        code = code_in(msg)
        html = msg.get_body(('html',)).get_content()
        assert code in html and 'expires in 5 minutes' in html
        ok = anon.post('/api/auth/otp/verify/', {'identifier': client_user.email, 'code': code}, format='json')
        assert ok.status_code == 200 and 'access' in ok.data


def test_every_role_receives_its_code_by_email(smtp_settings, anon, client_user, trainer_user, admin_user, maint_user):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        for user in (client_user, trainer_user, admin_user, maint_user):
            assert anon.post('/api/auth/otp/request/', {'identifier': user.email}, format='json').status_code == 200
        assert sorted(m['to'][0] for m in srv.messages) == sorted([client_user.email, trainer_user.email, admin_user.email, maint_user.email])


def test_new_member_registration_code_goes_by_email(smtp_settings, anon):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        r = anon.post('/api/auth/otp/register/request/', {'full_name': 'New Member', 'email': 'newbie@example.com', 'phone': '9876501234'}, format='json')
        assert r.status_code in (200, 201), r.data
        assert srv.messages and srv.messages[0]['to'] == ['newbie@example.com']
        assert 'finish creating your account' in srv.messages[0]['message'].get_body(('plain',)).get_content()


def test_starttls_on_port_587_style_connection(smtp_settings, tmp_path, monkeypatch, client_user, anon):
    ctx, crt = cert(tmp_path)
    monkeypatch.setenv('SSL_CERT_FILE', str(crt))
    with FakeSMTP(credentials=(USER, PW), tls_context=ctx) as srv:
        smtp_settings.EMAIL_PORT, smtp_settings.EMAIL_USE_TLS = srv.port, True
        assert anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json').status_code == 200
        assert len(srv.messages) == 1


def test_implicit_ssl_on_port_465_style_connection(smtp_settings, tmp_path, monkeypatch, client_user, anon):
    ctx, crt = cert(tmp_path)
    monkeypatch.setenv('SSL_CERT_FILE', str(crt))
    with FakeSMTP(credentials=(USER, PW), tls_context=ctx, implicit_ssl=True) as srv:
        smtp_settings.EMAIL_PORT, smtp_settings.EMAIL_USE_SSL = srv.port, True
        assert anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json').status_code == 200
        assert len(srv.messages) == 1


def test_an_untrusted_certificate_is_refused_not_ignored(smtp_settings, tmp_path, client_user, anon):
    ctx, _ = cert(tmp_path)           # self-signed and NOT trusted by this process
    with FakeSMTP(credentials=(USER, PW), tls_context=ctx) as srv:
        smtp_settings.EMAIL_PORT, smtp_settings.EMAIL_USE_TLS = srv.port, True
        r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
        assert r.status_code == 503 and srv.messages == []


def test_wrong_password_gives_a_calm_503_and_leaks_nothing(smtp_settings, client_user, anon, caplog):
    smtp_settings.EMAIL_HOST_PASSWORD = 'wrong-password-9'
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        with caplog.at_level(logging.WARNING):
            r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
        assert r.status_code == 503
        body = str(r.data)
        assert 'wrong-password-9' not in body and PW not in body and 'smtplib' not in body and 'Traceback' not in body
        assert 'wrong-password-9' not in caplog.text and PW not in caplog.text
        assert 'user name or password' in caplog.text                      # the operator is told what to fix
        assert not OneTimeCode.objects.filter(destination=client_user.email).exists()      # no dead code is left behind
        assert srv.messages == []


def test_unreachable_mail_server_gives_503(smtp_settings, client_user, anon):
    smtp_settings.EMAIL_PORT = 1            # nothing listens here
    r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
    assert r.status_code == 503


def test_from_address_the_provider_rejects_is_reported(smtp_settings, client_user, anon, caplog):
    with FakeSMTP(credentials=(USER, PW), allowed_sender='someone.else@flexoryn.test') as srv:
        smtp_settings.EMAIL_PORT = srv.port
        with caplog.at_level(logging.WARNING):
            assert anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json').status_code == 503
        assert 'From address' in caplog.text


def test_reply_to_is_added_when_configured(smtp_settings, client_user):
    smtp_settings.EMAIL_REPLY_TO = 'help@flexoryn.test'
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        otp_delivery.send_email(client_user.email, '123456', 'login')
        assert srv.messages[0]['message']['Reply-To'] == 'help@flexoryn.test'


# ---- the test_email command ------------------------------------------------------------------------------------------------------

def run_cmd(*args):
    out = io.StringIO()
    call_command('test_email', *args, stdout=out)
    return out.getvalue()


def test_test_email_command_sends_a_message(smtp_settings):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        out = run_cmd('--to', 'me@example.com')
        assert 'Connection: OK (signed in)' in out and 'Sent to me@example.com' in out
        assert PW not in out and srv.messages[0]['to'] == ['me@example.com']


def test_test_email_connect_only_sends_nothing(smtp_settings):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        assert 'Connection: OK' in run_cmd('--connect-only')
        assert srv.messages == []


def test_test_email_command_explains_a_wrong_password(smtp_settings):
    smtp_settings.EMAIL_HOST_PASSWORD = 'nope-nope'
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        with pytest.raises(CommandError, match='user name or password'):
            run_cmd('--to', 'me@example.com')


def test_test_email_command_in_console_mode_says_nothing_leaves_the_machine(settings):
    settings.EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    settings.EMAIL_IS_SMTP = False
    assert 'NOT SMTP' in run_cmd('--to', 'me@example.com')


# ---- production safety check ------------------------------------------------------------------------------------------------------

def ids(settings_changes, **kw):
    for k, v in settings_changes.items():
        setattr(kw['settings'], k, v)
    return {m.id for m in checks.run_checks(include_deployment_checks=True) if m.id.startswith('accounts.')}


def test_production_check_fails_without_smtp(settings):
    assert 'accounts.E001' in ids({'EMAIL_IS_SMTP': False}, settings=settings)


def test_production_check_fails_with_missing_login(settings):
    assert 'accounts.E002' in ids({'EMAIL_IS_SMTP': True, 'EMAIL_HOST': 'localhost', 'EMAIL_HOST_USER': '', 'EMAIL_HOST_PASSWORD': ''}, settings=settings)


def test_production_check_warns_about_plain_text_and_placeholder_from(settings):
    found = ids({'EMAIL_IS_SMTP': True, 'EMAIL_HOST': 'smtp.x.com', 'EMAIL_HOST_USER': 'a@x.com', 'EMAIL_HOST_PASSWORD': 'p',
                 'EMAIL_USE_TLS': False, 'EMAIL_USE_SSL': False, 'DEFAULT_FROM_EMAIL': 'Flexoryn AI <no-reply@flexoryn.local>'}, settings=settings)
    assert {'accounts.W001', 'accounts.W002'} <= found and not {'accounts.E001', 'accounts.E002'} & found


def test_production_check_is_quiet_for_a_good_set_up(settings):
    assert ids({'EMAIL_IS_SMTP': True, 'EMAIL_HOST': 'smtp.gmail.com', 'EMAIL_HOST_USER': USER, 'EMAIL_HOST_PASSWORD': 'p', 'EMAIL_USE_TLS': True,
                'EMAIL_USE_SSL': False, 'DEFAULT_FROM_EMAIL': f'Flexoryn AI <{USER}>'}, settings=settings) == set()


# ---- how the .env values become settings ------------------------------------------------------------------------------------------

def load(**env):
    base = {'PATH': os.environ['PATH'], 'DJANGO_SETTINGS_MODULE': 'fitnexa.settings', 'DJANGO_DEBUG': 'true', 'DB_PASSWORD': 'x'}
    code = ('from django.conf import settings as s;'
            'print("|".join(str(getattr(s,k)) for k in ("EMAIL_IS_SMTP","EMAIL_PORT","EMAIL_USE_TLS","EMAIL_USE_SSL","EMAIL_HOST_PASSWORD","DEFAULT_FROM_EMAIL")))')
    r = subprocess.run([sys.executable, '-c', code], env={**base, **env}, capture_output=True, text=True, cwd=BACKEND)
    return r


def test_development_prints_codes_until_smtp_is_filled_in():
    assert load(EMAIL_HOST='', EMAIL_HOST_USER='', EMAIL_HOST_PASSWORD='').stdout.startswith('False|')


def test_filling_in_the_three_values_turns_real_sending_on_even_in_development():
    r = load(EMAIL_HOST='smtp.gmail.com', EMAIL_HOST_USER='me@gmail.com', EMAIL_HOST_PASSWORD='abcd efgh ijkl mnop')
    assert r.stdout.strip() == 'True|587|True|False|abcdefghijklmnop|Flexoryn AI <me@gmail.com>', r.stderr


def test_ssl_switch_moves_to_port_465():
    r = load(EMAIL_HOST='smtp.zoho.in', EMAIL_HOST_USER='me@x.in', EMAIL_HOST_PASSWORD='p', EMAIL_USE_SSL='true')
    assert r.stdout.strip().startswith('True|465|False|True|'), r.stderr


def test_both_tls_and_ssl_is_a_config_error():
    r = load(EMAIL_HOST='smtp.x.com', EMAIL_HOST_USER='a@x.com', EMAIL_HOST_PASSWORD='p', EMAIL_USE_SSL='true', EMAIL_USE_TLS='true')
    assert r.returncode != 0 and 'only one of EMAIL_USE_TLS' in r.stderr


# ---- the screen must say what really happened -------------------------------------------------------------------------------------

def test_response_says_the_code_was_only_printed_when_smtp_is_not_set_up(settings, client_user, anon):
    settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
    settings.EMAIL_IS_SMTP = False
    r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
    assert r.status_code == 200 and r.data['live'] is False


def test_response_says_live_when_smtp_really_sends(smtp_settings, client_user, anon):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
        assert r.data['live'] is True


def test_unknown_and_known_accounts_get_the_same_delivery_facts(smtp_settings, client_user, anon):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        known = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json').data
        unknown = anon.post('/api/auth/otp/request/', {'identifier': 'nobody@example.com'}, format='json').data
        assert set(known) == set(unknown) and known['live'] == unknown['live']
        assert len(srv.messages) == 1            # only the real account got mail


def test_config_says_whether_email_is_really_delivered(smtp_settings, anon):
    d = anon.get('/api/auth/config/').data
    assert d['email_live'] is True and 'sms' not in str(d).lower() and 'channels' not in d and 'delivery' not in d


def test_a_request_reports_live_delivery_when_smtp_is_set_up(smtp_settings, client_user, anon):
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        r = anon.post('/api/auth/otp/request/', {'identifier': client_user.email}, format='json')
        assert r.status_code == 200 and r.data['live'] is True and r.data['channel'] == 'email'


def test_email_lookup_ignores_letter_case(smtp_settings, client_user, anon):
    client_user.email = 'Mixed.Case@Example.com'
    client_user.save()
    with FakeSMTP(credentials=(USER, PW)) as srv:
        smtp_settings.EMAIL_PORT = srv.port
        assert anon.post('/api/auth/otp/request/', {'identifier': 'mixed.case@example.com'}, format='json').status_code == 200
        assert len(srv.messages) == 1
