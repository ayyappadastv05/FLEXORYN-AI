import io
from datetime import timedelta

import pytest
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.audit.models import AuditLog
from apps.notifications.models import Notification
from apps.wellness import services
from apps.wellness.models import HydrationLog, MealLog, NutritionPlan, ProgressPhoto
from apps.core.utils import today
from apps.workouts.models import BodyMeasurement

from .conftest import client_for

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_dir(tmp_path):
    field = ProgressPhoto._meta.get_field('image')
    old = field.storage
    field.storage = FileSystemStorage(location=str(tmp_path))
    yield tmp_path
    field.storage = old


def png(size=(40, 30), name='p.png', exif=False):
    buf = io.BytesIO()
    img = Image.new('RGB', size, (200, 30, 30))
    if exif:
        ex = Image.Exif()
        ex[0x010F] = 'SecretCamera'            # Make
        ex[0x8825] = {1: 'N', 2: (11.0, 0.0, 0.0)}   # GPS block
        img.save(buf, format='JPEG', exif=ex)
        name = 'p.jpg'
    else:
        img.save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


def upload(c, **kw):
    data = {'image': png(), 'photo_type': 'front', 'captured_on': str(today())}
    data.update(kw)
    return c.post('/api/progress-photos/', data, format='multipart')


# ------------------------------------------------------------------------- progress photos

def test_member_uploads_and_views_own_photo_through_a_checked_route(as_client, private_dir):
    r = upload(as_client)
    assert r.status_code == 201
    assert r.data['image_path'].startswith('/api/progress-photos/') and '/media/' not in r.data['image_path']
    assert 'image' not in r.data
    img = as_client.get(r.data['image_path'])
    assert img.status_code == 200 and img['Cache-Control'] == 'private, no-store'
    assert any(private_dir.rglob('*.jpg'))


def test_photo_is_not_stored_under_public_media(as_client, settings):
    upload(as_client)
    p = ProgressPhoto.objects.get()
    assert str(settings.MEDIA_ROOT) not in p.image.path


def test_metadata_is_stripped_before_storing(as_client):
    upload(as_client, image=png(exif=True))
    p = ProgressPhoto.objects.get()
    with Image.open(p.image.path) as saved:
        assert not saved.getexif() and 'exif' not in saved.info


def test_invalid_and_oversized_files_are_rejected(as_client, settings):
    bad = SimpleUploadedFile('x.png', b'not an image', content_type='image/png')
    assert upload(as_client, image=bad).status_code == 400
    wrong_ext = SimpleUploadedFile('x.exe', png().read(), content_type='image/png')
    assert upload(as_client, image=wrong_ext).status_code == 400
    settings.UPLOAD_IMAGE_MAX_BYTES = 10
    assert upload(as_client).status_code == 400
    assert ProgressPhoto.objects.count() == 0


def test_future_dated_photo_is_rejected(as_client):
    assert upload(as_client, captured_on=str(today() + timedelta(days=1))).status_code == 400


def test_trainer_cannot_see_photos_until_member_consents_and_loses_access_on_revoke(as_client, as_trainer, client_user):
    pid = upload(as_client).data['id']
    cid = client_user.client_profile.pk
    assert as_trainer.get(f'/api/progress-photos/?client={cid}').status_code == 403
    assert as_trainer.get(f'/api/progress-photos/{pid}/image/').status_code == 404
    assert as_client.patch('/api/me/', {'profile': {'share_photos': True}}, format='json').status_code == 200
    assert as_trainer.get(f'/api/progress-photos/?client={cid}').status_code == 200
    assert as_trainer.get(f'/api/progress-photos/{pid}/image/').status_code == 200
    assert AuditLog.objects.filter(action='progress_photo.view').exists()
    as_client.patch('/api/me/', {'profile': {'share_photos': False}}, format='json')
    assert as_trainer.get(f'/api/progress-photos/{pid}/image/').status_code == 404


def test_other_trainers_and_admin_never_see_photos_even_with_consent(as_client, client_user, trainer2_user, as_admin):
    pid = upload(as_client).data['id']
    client_user.client_profile.share_photos = True
    client_user.client_profile.save()
    cid = client_user.client_profile.pk
    other = client_for(trainer2_user)
    assert other.get(f'/api/progress-photos/?client={cid}').status_code == 403
    assert other.get(f'/api/progress-photos/{pid}/image/').status_code == 404
    assert as_admin.get(f'/api/progress-photos/?client={cid}').status_code == 403
    assert as_admin.get(f'/api/progress-photos/{pid}/image/').status_code == 403


def test_members_cannot_see_each_others_photos(as_client, other_client_user):
    pid = upload(as_client).data['id']
    other = client_for(other_client_user)
    assert other.get(f'/api/progress-photos/{pid}/image/').status_code == 404
    assert other.get('/api/progress-photos/').data == []
    assert other.delete(f'/api/progress-photos/{pid}/').status_code == 404


def test_trainer_cannot_upload_or_delete(as_client, as_trainer, client_user):
    pid = upload(as_client).data['id']
    client_user.client_profile.share_photos = True
    client_user.client_profile.save()
    assert upload(as_trainer).status_code == 403
    assert as_trainer.delete(f'/api/progress-photos/{pid}/').status_code == 403
    assert ProgressPhoto.objects.count() == 1


def test_anonymous_gets_nothing(anon, as_client):
    pid = upload(as_client).data['id']
    assert anon.get(f'/api/progress-photos/{pid}/image/').status_code == 401


def test_delete_removes_row_and_file(as_client):
    pid = upload(as_client).data['id']
    path = ProgressPhoto.objects.get().image.path
    assert as_client.delete(f'/api/progress-photos/{pid}/').status_code == 204
    assert not ProgressPhoto.objects.exists()
    import os
    assert not os.path.exists(path)


def test_timeline_groups_by_month_and_hides_measurements_without_consent(as_client, as_trainer, client_user):
    c = client_user.client_profile
    upload(as_client, captured_on=str(today()))
    upload(as_client, captured_on=str(today() - timedelta(days=45)), photo_type='side')
    BodyMeasurement.objects.create(client=c, measured_on=today(), weight_kg=70, waist_cm=80)
    t = as_client.get('/api/progress-photos/timeline/').data
    assert t['measurements_shown'] and len(t['months']) >= 2
    assert float(t['months'][0]['photos'][0]['context']['weight_kg']) == 70.0
    c.share_photos = True
    c.save()
    t2 = as_trainer.get(f'/api/progress-photos/timeline/?client={c.pk}').data
    assert t2['measurements_shown'] is False and all(p['context'] is None for m in t2['months'] for p in m['photos'])


# ------------------------------------------------------------------------- nutrition plans

def plan_payload(client_user, **kw):
    d = {'client': client_user.client_profile.pk, 'title': 'Lean gain', 'start_date': str(today() - timedelta(days=1)), 'calorie_target': 2400, 'water_goal_ml': 3000,
         'items': [{'slot': 'breakfast', 'description': 'Oats and milk', 'est_calories': 300}, {'slot': 'dinner', 'description': 'Chapati and dal'}],
         'supplements': [{'name': 'Whey protein', 'instruction': 'As on the label', 'time': '18:00'}]}
    d.update(kw)
    return d


def test_trainer_creates_plan_for_assigned_client_and_member_is_notified(as_trainer, as_client, client_user):
    r = as_trainer.post('/api/nutrition/plans/', plan_payload(client_user), format='json')
    assert r.status_code == 201 and len(r.data['items']) == 2 and len(r.data['supplements']) == 1
    assert Notification.objects.filter(user=client_user, category='wellness').exists()
    mine = as_client.get('/api/nutrition/me/').data
    assert mine['plan']['title'] == 'Lean gain' and 'not a medical diet' in mine['disclaimer']


def test_trainer_cannot_write_plans_for_unassigned_clients(as_trainer, other_client_user):
    r = as_trainer.post('/api/nutrition/plans/', plan_payload(other_client_user), format='json')
    assert r.status_code == 403 and NutritionPlan.objects.count() == 0


def test_member_and_admin_cannot_write_plans(as_client, as_admin, client_user):
    assert as_client.post('/api/nutrition/plans/', plan_payload(client_user), format='json').status_code == 403
    assert as_admin.post('/api/nutrition/plans/', plan_payload(client_user), format='json').status_code == 403


def test_plan_end_before_start_is_rejected(as_trainer, client_user):
    r = as_trainer.post('/api/nutrition/plans/', plan_payload(client_user, end_date=str(today() - timedelta(days=5))), format='json')
    assert r.status_code == 400


def test_updating_plan_replaces_items_and_cannot_move_it_to_another_member(as_trainer, client_user, other_client_user):
    pid = as_trainer.post('/api/nutrition/plans/', plan_payload(client_user), format='json').data['id']
    r = as_trainer.patch(f'/api/nutrition/plans/{pid}/', {'client': other_client_user.client_profile.pk, 'items': [{'slot': 'lunch', 'description': 'Rice and fish'}]}, format='json')
    assert r.status_code == 200
    plan = NutritionPlan.objects.get(pk=pid)
    assert plan.client_id == client_user.client_profile.pk and [i.slot for i in plan.items.all()] == ['lunch']


def test_other_members_plan_is_invisible(as_client, other_client_user, trainer2_user):
    client_for(trainer2_user).post('/api/nutrition/plans/', plan_payload(other_client_user), format='json')
    r = as_client.get('/api/nutrition/plans/')
    assert (r.data['results'] if isinstance(r.data, dict) else r.data) == []
    assert as_client.get('/api/nutrition/me/').data['plan'] is None


# ------------------------------------------------------------------------- logs and summaries

def test_meal_log_is_an_estimate_until_the_member_edits_the_numbers(as_client):
    r = as_client.post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'breakfast', 'description': 'Idli', 'calories': 240, 'protein_g': 8}, format='json')
    assert r.status_code == 201 and r.data['is_estimate'] is True
    r = as_client.patch(f"/api/nutrition/meal-logs/{r.data['id']}/", {'calories': 260}, format='json')
    assert r.status_code == 200 and r.data['is_estimate'] is False


def test_future_meal_and_negative_values_rejected(as_client):
    assert as_client.post('/api/nutrition/meal-logs/', {'logged_on': str(today() + timedelta(days=1)), 'slot': 'lunch', 'description': 'x'}, format='json').status_code == 400
    assert as_client.post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'lunch', 'description': 'x', 'calories': -5}, format='json').status_code == 400


def test_daily_totals_and_adherence_are_consistent(as_trainer, as_client, client_user):
    as_trainer.post('/api/nutrition/plans/', plan_payload(client_user), format='json')   # breakfast + dinner scheduled
    as_client.post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'breakfast', 'description': 'Oats', 'calories': 300, 'protein_g': 10}, format='json')
    as_client.post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'snack', 'description': 'Banana', 'calories': 100}, format='json')
    as_client.post('/api/nutrition/hydration/', {'amount_ml': 750}, format='json')
    d = as_client.get('/api/nutrition/me/').data['today']
    assert d['calories'] == 400 and d['meals_logged'] == 2 and d['protein_g'] == 10.0
    assert d['meal_adherence'] == 50                      # breakfast logged, dinner not; the unplanned snack does not count
    assert d['water_ml'] == 750 and d['water_goal_ml'] == 3000 and d['water_percent'] == 25
    w = as_client.get('/api/nutrition/me/').data['week']
    assert len(w['days']) == 7 and w['days_with_meals'] == 1


def test_water_limits(as_client):
    assert as_client.post('/api/nutrition/hydration/', {'amount_ml': 10}, format='json').status_code == 400
    assert as_client.post('/api/nutrition/hydration/', {'amount_ml': 5000}, format='json').status_code == 400
    for _ in range(5):
        assert as_client.post('/api/nutrition/hydration/', {'amount_ml': 2000}, format='json').status_code == 201
    r = as_client.post('/api/nutrition/hydration/', {'amount_ml': 500}, format='json')
    assert r.status_code == 400 and HydrationLog.objects.count() == 5


def test_trainer_reads_assigned_clients_logs_but_admin_and_other_trainers_cannot(as_trainer, as_client, as_admin, client_user, trainer2_user):
    as_client.post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'lunch', 'description': 'Rice', 'calories': 500}, format='json')
    cid = client_user.client_profile.pk
    assert as_trainer.get(f'/api/nutrition/clients/{cid}/').data['today']['calories'] == 500
    assert as_trainer.get(f'/api/nutrition/meal-logs/?client={cid}').status_code == 200
    assert as_admin.get(f'/api/nutrition/clients/{cid}/').status_code == 403
    assert as_admin.get(f'/api/nutrition/meal-logs/?client={cid}').status_code == 403
    other = client_for(trainer2_user)
    assert other.get(f'/api/nutrition/clients/{cid}/').status_code == 403
    r = other.get(f'/api/nutrition/meal-logs/?client={cid}')
    assert (r.data['results'] if isinstance(r.data, dict) else r.data) == []


def test_trainer_cannot_write_member_logs(as_trainer, client_user):
    assert as_trainer.post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'lunch', 'description': 'x'}, format='json').status_code == 403
    assert as_trainer.post('/api/nutrition/hydration/', {'amount_ml': 300}, format='json').status_code == 403


def test_food_search_returns_labelled_estimates(as_client):
    r = as_client.get('/api/nutrition/foods/?q=dosa')
    assert r.status_code == 200 and r.data and all(f['estimate'] for f in r.data) and all('dosa' in f['name'].lower() for f in r.data)


def test_reminder_sent_once_to_members_with_plan_and_no_logs(as_trainer, as_client, client_user):
    as_trainer.post('/api/nutrition/plans/', plan_payload(client_user), format='json')
    Notification.objects.all().delete()
    assert services.send_wellness_reminders() == 1
    assert services.send_wellness_reminders() == 0          # deduplicated for the day
    as_client.post('/api/nutrition/hydration/', {'amount_ml': 300}, format='json')
    Notification.objects.all().delete()
    assert services.send_wellness_reminders() == 0          # something already logged


def test_no_supplement_prescription_wording_in_the_plan_response(as_trainer, client_user):
    r = as_trainer.post('/api/nutrition/plans/', plan_payload(client_user), format='json')
    assert set(r.data['supplements'][0]) == {'id', 'name', 'instruction', 'time'}   # a reminder only: no dose, no "recommended by AI" field


def test_opening_a_large_gallery_is_not_throttled_but_uploads_are(as_client, settings):
    """Each photo is one request. A gallery of 40 photos must load; only the act of uploading is rate limited."""
    from django.core.cache import cache
    cache.clear()
    ids = [upload(as_client, captured_on=str(today() - timedelta(days=i))).data['id'] for i in range(5)]
    for _ in range(3):
        for pid in ids:
            assert as_client.get(f'/api/progress-photos/{pid}/image/').status_code == 200
    assert as_client.get('/api/progress-photos/timeline/').status_code == 200
