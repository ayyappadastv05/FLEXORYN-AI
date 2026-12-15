from datetime import time

import pytest
from django.utils import timezone

from apps.notifications.models import Notification, NotificationDelivery, NotificationPreference
from apps.notifications.services import in_quiet_hours, notify

pytestmark = pytest.mark.django_db
URL = '/api/notifications/preferences/'


def test_defaults_and_save(as_client):
    d = as_client.get(URL).data
    assert d['muted_categories'] == [] and d['push_enabled'] is True and any(c['locked'] for c in d['categories'])
    r = as_client.put(URL, {'muted_categories': ['wellness', 'attendance'], 'quiet_start': '22:00', 'quiet_end': '06:00', 'push_enabled': False}, format='json')
    assert r.status_code == 200 and r.data['quiet_start'] == '22:00' and r.data['muted_categories'] == ['attendance', 'wellness']


def test_validation(as_client):
    assert as_client.put(URL, {'muted_categories': ['payment']}, format='json').status_code == 400      # always on
    assert as_client.put(URL, {'muted_categories': ['nonsense']}, format='json').status_code == 400
    assert as_client.put(URL, {'quiet_start': '22:00', 'quiet_end': None}, format='json').status_code == 400
    assert as_client.put(URL, {'quiet_start': '07:00', 'quiet_end': '07:00'}, format='json').status_code == 400
    assert as_client.put(URL, {'quiet_start': '25:00', 'quiet_end': '06:00'}, format='json').status_code == 400


def test_muted_category_is_not_created_but_always_on_still_arrives(client_user, as_client):
    as_client.put(URL, {'muted_categories': ['wellness']}, format='json')
    assert notify(client_user, 'Log meals', 'x', 'wellness') == []
    assert notify(client_user, 'Payment failed', 'x', 'payment') != []
    log = NotificationDelivery.objects.filter(user=client_user)
    assert log.filter(outcome='suppressed_muted', title='Log meals').exists() and log.filter(outcome='delivered', category='payment').exists()


def test_always_on_category_cannot_be_muted_even_if_stored_directly(client_user):
    NotificationPreference.objects.create(user=client_user, muted_categories=['payment', 'wellness'])
    assert notify(client_user, 'Payment failed', 'x', 'payment')
    assert notify(client_user, 'Nutrition', 'x', 'wellness') == []


def test_quiet_hours_hold_back_reminders_without_burning_the_dedupe_key(client_user, monkeypatch):
    NotificationPreference.objects.create(user=client_user, quiet_start=time(0, 0), quiet_end=time(23, 59, 59))      # always quiet for the test
    assert notify(client_user, 'Reminder', 'x', 'wellness', dedupe_key='k1') == []
    assert not Notification.objects.exists() and NotificationDelivery.objects.filter(outcome='suppressed_quiet').exists()
    NotificationPreference.objects.filter(user=client_user).update(quiet_start=None, quiet_end=None)
    assert len(notify(client_user, 'Reminder', 'x', 'wellness', dedupe_key='k1')) == 1                              # next run delivers it
    assert notify(client_user, 'Reminder', 'x', 'wellness', dedupe_key='k1') == []                                  # and only once


def test_quiet_hours_do_not_hold_back_event_notices_without_a_key(client_user):
    NotificationPreference.objects.create(user=client_user, quiet_start=time(0, 0), quiet_end=time(23, 59, 59))
    assert len(notify(client_user, 'Your repair was verified', 'x', 'equipment')) == 1


def test_window_across_midnight():
    p = NotificationPreference(quiet_start=time(22, 0), quiet_end=time(6, 0))
    mk = lambda h: timezone.make_aware(timezone.datetime(2026, 11, 24, h, 0))
    assert in_quiet_hours(p, mk(23)) and in_quiet_hours(p, mk(2)) and not in_quiet_hours(p, mk(12))
    assert not in_quiet_hours(None) and not in_quiet_hours(NotificationPreference())


def test_delivery_log_is_private_to_each_person(as_client, as_trainer, client_user):
    notify(client_user, 'Hello', 'x', 'system')
    assert [r['title'] for r in as_client.get('/api/notifications/delivery-log/').data['results']] == ['Hello']
    assert as_trainer.get('/api/notifications/delivery-log/').data['results'] == []


def test_preferences_cannot_touch_another_user(as_client, as_trainer, client_user):
    as_client.put(URL, {'muted_categories': ['workout']}, format='json')
    assert as_trainer.get(URL).data['muted_categories'] == []
    assert not NotificationPreference.objects.filter(user__role='trainer').exists()


def test_fcm_enabled_logs_that_push_was_not_sent(client_user, settings):
    settings.FCM_ENABLED = True
    notify(client_user, 'x', 'y', 'system')
    assert NotificationDelivery.objects.filter(channel='push', outcome='skipped_no_provider').exists()
