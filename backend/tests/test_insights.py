from datetime import timedelta
from decimal import Decimal

import pytest

from apps.ai import gemini, insights
from apps.ai.models import ProgressInsight
from apps.core.utils import today
from apps.notifications.models import Notification
from apps.wellness.models import MealLog
from apps.workouts.models import BodyMeasurement, RecoveryRecord

from .conftest import client_for
from .factories import give_membership

pytestmark = pytest.mark.django_db
URL = '/api/ai/insights/'


@pytest.fixture
def data(client_user):
    from apps.attendance.models import AttendanceEvent
    from django.utils import timezone
    give_membership(client_user)
    c = client_user.client_profile
    for d in range(1, 20, 2):
        t = timezone.now() - timedelta(days=d)
        AttendanceEvent.objects.create(member=c, checked_in_at=t, checked_out_at=t + timedelta(hours=1), status='closed', source='gate_qr')
    for d in (2, 6, 10):
        MealLog.objects.create(client=c, logged_on=today() - timedelta(days=d), slot='lunch', description='Rice', calories=500)
    BodyMeasurement.objects.create(client=c, measured_on=today() - timedelta(days=25), weight_kg=Decimal('80.0'))
    BodyMeasurement.objects.create(client=c, measured_on=today() - timedelta(days=1), weight_kg=Decimal('78.5'))
    RecoveryRecord.objects.create(client=c, recorded_on=today() - timedelta(days=1), sleep_hours=Decimal('5.5'), soreness=4, fatigue=3)
    return c


def test_member_summary_has_source_counts_limitations_and_says_rules_produced_it(as_client, data):
    r = as_client.post(URL, {'days': 30}, format='json')
    assert r.status_code == 201 and r.data['provider'] == 'rules' and r.data['review_status'] == 'pending'
    assert r.data['source_records']['attendance_days'] == 10 and r.data['source_records']['measurements'] == 2
    assert any('photos' in l for l in r.data['limitations']) and any('not by a language model' in l for l in r.data['limitations'])
    areas = {f['area'] for f in r.data['findings']}
    assert {'Attendance', 'Meals', 'Weight', 'Recovery'} <= areas
    assert r.data['period_end'] == str(today())


def test_no_forbidden_claims_in_any_output(as_client, data):
    r = as_client.post(URL, {'days': 30}, format='json')
    blob = (r.data['summary'] + ' '.join(f['text'] for f in r.data['findings']) + ' '.join(r.data['suggestions'])).lower()
    for bad in ('body fat', 'body-fat', 'diagnos', 'supplement', 'predict', 'you will'):
        assert bad not in blob


def test_too_little_data_is_refused_not_invented(as_client, client_user):
    r = as_client.post(URL, {'days': 30}, format='json')
    assert r.status_code == 409 and 'too few' in r.data['detail'] if 'detail' in r.data else r.status_code == 409
    assert ProgressInsight.objects.count() == 0


def test_period_bounds_and_daily_limit(as_client, data):
    assert as_client.post(URL, {'days': 3}, format='json').status_code == 400
    assert as_client.post(URL, {'days': 400}, format='json').status_code == 400
    for _ in range(insights.MAX_PER_DAY):
        assert as_client.post(URL, {'days': 14}, format='json').status_code == 201
    assert as_client.post(URL, {'days': 14}, format='json').status_code == 429


def test_gemini_text_is_used_when_valid_and_ignored_when_it_makes_forbidden_claims(as_client, data, monkeypatch):
    monkeypatch.setattr(gemini, 'generate_json', lambda *a, **k: {'summary': 'You have been showing up steadily and logging meals; keep it going.'})
    assert as_client.post(URL, {'days': 30}, format='json').data['provider'] == 'gemini'
    monkeypatch.setattr(gemini, 'generate_json', lambda *a, **k: {'summary': 'Your body fat will drop and you should take creatine supplements daily.'})
    r = as_client.post(URL, {'days': 30}, format='json')
    assert r.data['provider'] == 'rules' and 'creatine' not in r.data['summary']
    def boom(*a, **k):
        raise gemini.GeminiUnavailable('down')
    monkeypatch.setattr(gemini, 'generate_json', boom)
    assert as_client.post(URL, {'days': 30}, format='json').data['provider'] == 'rules'


def test_gemini_is_only_sent_finished_findings_not_names_or_photos(as_client, data, monkeypatch):
    seen = {}
    monkeypatch.setattr(gemini, 'generate_json', lambda system, prompt, **k: seen.update(prompt=prompt, k=k) or {'summary': 'Short friendly summary of your recent activity.'})
    as_client.post(URL, {'days': 30}, format='json')
    assert 'Chitra' not in seen['prompt'] and 'client@test.dev' not in seen['prompt'] and not seen['k'].get('image_bytes')


def test_trainer_review_flow_and_member_notification(as_client, as_trainer, data):
    iid = as_client.post(URL, {'days': 30}, format='json').data['id']
    assert as_trainer.get(f'{URL}{iid}/').status_code == 404          # includes private data and the member has not shared it
    data.share_measurements = True
    data.save()
    assert as_trainer.get(f'{URL}{iid}/').status_code == 200
    r = as_trainer.post(f'{URL}{iid}/review/', {'decision': 'reviewed', 'comment': 'Good consistency. Add one more leg day.'}, format='json')
    assert r.data['review_status'] == 'reviewed' and r.data['reviewed_by_name'] == 'Tara Trainer'
    assert Notification.objects.filter(user=data.user, title__contains='reviewed').exists()
    assert as_client.post(f'{URL}{iid}/review/', {'decision': 'reviewed'}, format='json').status_code == 403


def test_trainer_generated_summary_leaves_out_private_data_without_consent(as_trainer, data):
    r = as_trainer.post(URL, {'client': data.pk, 'days': 30}, format='json')
    assert r.status_code == 201 and r.data['includes_private'] is False and r.data['source_records']['measurements'] == 0
    assert 'Weight' not in {f['area'] for f in r.data['findings']}


def test_other_trainer_admin_and_other_members_are_blocked(as_client, data, trainer2_user, as_admin, other_client_user):
    iid = as_client.post(URL, {'days': 30}, format='json').data['id']
    data.share_measurements = True
    data.save()
    assert client_for(trainer2_user).get(f'{URL}{iid}/').status_code == 404
    assert client_for(trainer2_user).post(URL, {'client': data.pk}, format='json').status_code == 403
    assert as_admin.get(URL).status_code == 403 and as_admin.get(f'{URL}{iid}/').status_code == 403
    assert client_for(other_client_user).get(f'{URL}{iid}/').status_code == 404
