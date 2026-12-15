"""Sign-in codes are email only. Nothing for text-message (SMS) codes may be left in the server, the settings or the web app."""
import re
from pathlib import Path

import pytest
from django.apps import apps
from django.conf import settings
from django.urls import get_resolver

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.django_db


def test_no_sms_settings_remain():
    names = [n for n in dir(settings) if n.isupper()]
    assert not [n for n in names if re.search(r'SMS|TWILIO|FAST2|TWOFACTOR|OTP_CONSOLE', n)]


def test_no_sms_routes_or_commands():
    urls = str(get_resolver().url_patterns)
    assert 'sms' not in urls.lower()
    assert not (ROOT / 'backend/apps/accounts/management/commands/test_sms.py').exists()


def test_user_has_no_phone_verified_flag_and_codes_have_one_channel():
    assert 'phone_verified' not in [f.name for f in apps.get_model('accounts', 'User')._meta.get_fields()]
    channels = [c[0] for c in apps.get_model('accounts', 'OneTimeCode').Channel.choices]
    assert channels == ['email']


def test_the_phone_number_stays_as_an_optional_contact_detail(anon, sent):
    body = {'full_name': 'Kavin Raj', 'email': 'kavin2@example.com'}
    assert anon.post('/api/auth/otp/register/request/', body, format='json').status_code == 200
    r = anon.post('/api/auth/otp/register/', {**body, 'code': sent[0]['code']}, format='json')
    assert r.status_code == 201 and r.data['user']['phone'] == '' and 'phone_verified' not in r.data['user']


def test_the_web_app_has_no_phone_code_screen():
    src = ROOT / 'frontend/src'
    text = '\n'.join(p.read_text(errors='ignore') for p in src.rglob('*') if p.suffix in ('.js', '.jsx'))
    assert not re.search(r'phone code|Phone code|verify_via|phone_verified|data-method=["\']phone|channel === .sms', text)
