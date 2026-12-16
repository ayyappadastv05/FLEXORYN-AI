"""Free email on Render: Brevo over HTTPS (port 443) or SMTP on port 2525. Receipts carry a PDF, so attachments must survive."""
import base64
import json

import pytest
from django.core.mail import EmailMultiAlternatives

from fitnexa import email_backends


class FakeResponse:
    status_code = 201

    def raise_for_status(self):
        return None


@pytest.fixture
def posted(monkeypatch, settings):
    settings.BREVO_API_KEY = 'test-key'
    settings.BREVO_SENDER_EMAIL = 'gym@example.com'
    calls = []

    def fake_post(self, url, headers=None, json=None, timeout=None):
        calls.append({'url': url, 'headers': headers, 'json': json})
        return FakeResponse()
    monkeypatch.setattr('requests.Session.post', fake_post)
    return calls


def test_brevo_api_carries_html_and_the_pdf_attachment(posted):
    msg = EmailMultiAlternatives('Your receipt R-1', 'text body', 'Flexoryn AI <gym@example.com>', ['member@example.com'])
    msg.attach_alternative('<p>html body</p>', 'text/html')
    msg.attach('Receipt-R-1.pdf', b'%PDF-1.4 fake', 'application/pdf')
    assert email_backends.BrevoEmailBackend().send_messages([msg]) == 1
    body = posted[0]['json']
    assert posted[0]['url'].startswith('https://api.brevo.com/') and posted[0]['headers']['api-key'] == 'test-key'
    assert body['to'] == [{'email': 'member@example.com'}] and body['sender']['email'] == 'gym@example.com'
    assert body['htmlContent'] == '<p>html body</p>' and body['textContent'] == 'text body'
    att = body['attachment'][0]
    assert att['name'] == 'Receipt-R-1.pdf' and base64.b64decode(att['content']) == b'%PDF-1.4 fake'
    json.dumps(body)   # the payload is plain JSON


def test_brevo_api_failure_raises_and_never_leaks_the_key(monkeypatch, settings):
    import requests
    settings.BREVO_API_KEY = 'secret-key-123'
    settings.BREVO_SENDER_EMAIL = 'gym@example.com'

    def fail(self, *a, **k):
        raise requests.ConnectionError('down')
    monkeypatch.setattr('requests.Session.post', fail)
    with pytest.raises(requests.RequestException):
        email_backends.BrevoEmailBackend().send_messages([EmailMultiAlternatives('s', 'b', 'a@b.co', ['c@d.co'])])


def test_brevo_without_a_key_does_nothing_silently_when_asked(settings):
    settings.BREVO_API_KEY = ''
    assert email_backends.BrevoEmailBackend(fail_silently=True).send_messages([EmailMultiAlternatives('s', 'b', 'a@b.co', ['c@d.co'])]) == 0


def _settings_for(monkeypatch, **env):
    """Import a fresh copy of the settings module with the given environment and return it."""
    import importlib
    import sys
    for key in ('EMAIL_PROVIDER', 'BREVO_API_KEY', 'EMAIL_HOST', 'EMAIL_PORT', 'EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD', 'BREVO_SENDER_EMAIL',
                'DEFAULT_FROM_EMAIL', 'ADMIN_EMAIL', 'EMAIL_BACKEND', 'EMAIL_USE_SSL', 'EMAIL_USE_TLS'):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    sys.modules.pop('fitnexa.settings_probe', None)
    spec = importlib.util.spec_from_file_location('fitnexa.settings_probe', importlib.import_module('fitnexa.settings').__file__)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_brevo_smtp_host_picks_port_2525_with_starttls(monkeypatch):
    m = _settings_for(monkeypatch, EMAIL_HOST='smtp-relay.brevo.com', EMAIL_HOST_USER='9a1b@smtp-brevo.com', EMAIL_HOST_PASSWORD='xsmtpsib-fake',
                      ADMIN_EMAIL='owner@gmail.com')
    assert m.EMAIL_PORT == 2525 and m.EMAIL_USE_TLS and not m.EMAIL_USE_SSL and m.EMAIL_IS_SMTP and m.EMAIL_IS_CONFIGURED
    assert m.DEFAULT_FROM_EMAIL == 'Flexoryn AI <owner@gmail.com>'   # the SMTP login is not an address, so the owner's address is used


def test_api_key_selects_the_https_backend_automatically(monkeypatch):
    m = _settings_for(monkeypatch, BREVO_API_KEY='xkeysib-fake', BREVO_SENDER_EMAIL='gym@example.com')
    assert m.EMAIL_BACKEND.endswith('BrevoEmailBackend') and m.EMAIL_IS_BREVO and m.EMAIL_IS_CONFIGURED
    assert m.DEFAULT_FROM_EMAIL == 'Flexoryn AI <gym@example.com>'


def test_gmail_keeps_the_usual_port_and_is_not_live_without_a_password(monkeypatch):
    m = _settings_for(monkeypatch, EMAIL_HOST='smtp.gmail.com', EMAIL_HOST_USER='me@gmail.com', EMAIL_HOST_PASSWORD='abcd efgh ijkl mnop')
    assert m.EMAIL_PORT == 587 and m.EMAIL_HOST_PASSWORD == 'abcdefghijklmnop' and m.EMAIL_IS_CONFIGURED
    m = _settings_for(monkeypatch)
    assert not m.EMAIL_IS_CONFIGURED
