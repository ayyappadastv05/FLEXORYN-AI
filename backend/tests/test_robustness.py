"""Junk in the URL must give a clean 4xx, never a server error (found by fuzzing every GET route)."""
import pytest

CLIENT_PARAM_ROUTES = ['/api/nutrition/plans/', '/api/nutrition/meal-logs/', '/api/nutrition/hydration/', '/api/workout-progress/summary/',
                       '/api/ai/insights/', '/api/chat/messages/', '/api/progress-photos/', '/api/exercises/1/alternatives/']
BAD = ['abc', '1.5', '%00', '-1', '99999999999999999999']


@pytest.mark.parametrize('url', CLIENT_PARAM_ROUTES)
@pytest.mark.parametrize('bad', BAD)
def test_trainer_bad_client_id_is_a_clean_error(as_trainer, url, bad):
    assert as_trainer.get(url, {'client': bad}).status_code < 500


@pytest.mark.parametrize('url', CLIENT_PARAM_ROUTES)
def test_member_bad_client_id_is_a_clean_error(as_client, url):
    assert as_client.get(url, {'client': 'abc'}).status_code < 500


def test_trainer_cannot_open_the_member_only_recovery_page(as_trainer, as_admin):
    assert as_trainer.get('/api/recovery/today/').status_code == 403
    assert as_admin.get('/api/recovery/today/').status_code == 403


def test_attendance_summary_survives_a_huge_days_value(as_admin):
    assert as_admin.get('/api/attendance/summary/', {'days': '99999999999999999999'}).status_code == 200
    assert as_admin.get('/api/attendance/summary/', {'days': '0'}).status_code == 200


def test_nested_list_validation_errors_give_a_clean_400(as_client):
    """A bad item inside a list used to crash the error handler (integer key) and return a 500."""
    r = as_client.post('/api/home-workout/sessions/', {'exercise': 1, 'started_at': '2026-01-01T10:00:00Z', 'duration_seconds': 10,
                                                       'records': [{'min_angle': 999, 'duration_ms': 1000}]}, format='json')
    assert r.status_code == 400 and r.data['detail'].startswith('Records: Item 1')
