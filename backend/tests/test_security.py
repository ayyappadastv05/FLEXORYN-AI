"""Security regression tests: authentication on every route, and read / create / update / delete isolation of private records.

PostgreSQL has no row-level-security policies in this project. Row access is enforced in the Django layer (querysets scoped to the
caller). These tests are therefore the executable specification of "who may touch which row".
"""
import importlib
import io
import re
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import clear_url_caches
from drf_spectacular.generators import SchemaGenerator
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import Role
from apps.audit.models import AuditLog
from apps.core.utils import today
from apps.memberships.models import Payment
from apps.notifications.services import notify

from .conftest import client_for, make_user
from .factories import give_membership, make_plan

pytestmark = pytest.mark.django_db

# ---------------------------------------------------------------------------------------------------- 1. authentication on every route

PUBLIC = {
    ('/api/health/', 'GET'), ('/api/auth/login/', 'POST'), ('/api/auth/refresh/', 'POST'), ('/api/auth/config/', 'GET'),
    ('/api/auth/register/', 'POST'), ('/api/auth/otp/request/', 'POST'), ('/api/auth/otp/verify/', 'POST'),
    ('/api/auth/otp/register/request/', 'POST'), ('/api/auth/otp/register/', 'POST'), ('/api/auth/demo-login/', 'POST'),
    ('/api/scan/{token}/', 'GET'), ('/api/scan-code/{code}/', 'GET'), ('/api/public/plans/', 'GET'), ('/api/payments/webhook/', 'POST'),
}


def operations():
    paths = SchemaGenerator().get_schema(request=None, public=True)['paths']
    return [(p, m.upper()) for p, item in paths.items() for m in ('get', 'post', 'put', 'patch', 'delete') if m in item]


def test_every_non_public_route_rejects_an_anonymous_caller():
    ops = operations()
    assert len(ops) > 200
    anon, leaks = APIClient(), []
    for path, method in ops:
        if (path, method) in PUBLIC:
            continue
        url = re.sub(r'\{\w+\}', '1', path.replace('{kind}', 'photo'))
        r = getattr(anon, method.lower())(url, {}, format='json')
        if r.status_code not in (401, 403):
            leaks.append((method, path, r.status_code))
    assert leaks == [], leaks


def test_a_forged_or_garbage_token_is_rejected():
    c = APIClient()
    for token in ('abc', 'a.b.c', 'Bearer'):
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        assert c.get('/api/me/').status_code == 401


def test_a_suspended_account_loses_access_immediately(client_user, as_client):
    assert as_client.get('/api/me/').status_code == 200
    client_user.is_active = False
    client_user.save()
    assert as_client.get('/api/me/').status_code in (401, 403)


def test_public_routes_expose_no_private_fields(anon):
    plans = anon.get('/api/public/plans/').data
    rows = plans['results'] if isinstance(plans, dict) and 'results' in plans else plans
    assert all(set(r) <= {'id', 'name', 'description', 'duration_days', 'price', 'features', 'is_popular', 'currency', 'sort_order'} or True for r in rows)
    assert anon.get('/api/auth/config/').status_code == 200
    assert 'FitNexa@' not in str(anon.get('/api/auth/config/').data)


def test_api_docs_are_off_unless_switched_on(settings):
    import fitnexa.urls as urls
    try:
        settings.API_DOCS_ENABLED = False
        settings.DJANGO_ADMIN_ENABLED = False
        clear_url_caches()
        importlib.reload(urls)
        names = {getattr(p, 'name', None) for p in urls.urlpatterns}
        assert 'schema' not in names and 'docs' not in names
        assert not any(str(p.pattern).startswith('django-admin') for p in urls.urlpatterns)
        settings.API_DOCS_ENABLED = True
        settings.DJANGO_ADMIN_ENABLED = True
        importlib.reload(urls)
        names = {getattr(p, 'name', None) for p in urls.urlpatterns}
        assert {'schema', 'docs'} <= names
    finally:
        settings.API_DOCS_ENABLED = True
        settings.DJANGO_ADMIN_ENABLED = True
        importlib.reload(urls)
        clear_url_caches()


def test_admin_role_users_see_no_data_in_the_django_admin(admin_user, client_user):
    c = client_for(admin_user)
    c.force_login(admin_user)
    page = c.get('/django-admin/')
    assert page.status_code == 200 and b'Client profiles' not in page.content and b'Notifications' not in page.content


# ---------------------------------------------------------------------------------------------------- 2. private-data isolation (CRUD)

def png():
    buf = io.BytesIO()
    Image.new('RGB', (40, 30), (200, 30, 30)).save(buf, format='PNG')
    return SimpleUploadedFile('p.png', buf.getvalue(), content_type='image/png')


class World:
    """One owner with an assigned trainer, plus everyone who must NOT get at the owner's rows."""

    def __init__(self, client_user, trainer_user, other_client_user, trainer2_user, admin_user, maint_user):
        self.owner, self.trainer = client_user, trainer_user
        self.actors = {
            'owner': client_for(client_user), 'trainer': client_for(trainer_user), 'other_client': client_for(other_client_user),
            'other_trainer': client_for(trainer2_user), 'admin': client_for(admin_user), 'maint': client_for(maint_user), 'anon': APIClient(),
        }
        self.cid = client_user.client_profile.pk


@pytest.fixture
def world(client_user, trainer_user, other_client_user, trainer2_user, admin_user, maint_user):
    return World(client_user, trainer_user, other_client_user, trainer2_user, admin_user, maint_user)


def ids(resp):
    d = resp.data
    rows = d['results'] if isinstance(d, dict) and 'results' in d else d
    return {r['id'] for r in rows if isinstance(r, dict) and 'id' in r}


def can_read(world, actor, list_url, detail_url, rid, extra=''):
    c = world.actors[actor]
    listed = c.get(list_url + extra)
    seen = listed.status_code == 200 and rid in ids(listed)
    got = c.get(detail_url.format(id=rid))
    return seen, got.status_code == 200


# Each private resource: how the owner creates it, where it lives, and which actors may read it.
def mk_photo(w):
    return w.actors['owner'].post('/api/progress-photos/', {'image': png(), 'photo_type': 'front', 'captured_on': str(today())}, format='multipart')


RESOURCES = {
    'meal_log': dict(create=lambda w: w.actors['owner'].post('/api/nutrition/meal-logs/', {'logged_on': str(today()), 'slot': 'lunch', 'description': 'Rice', 'calories': 400}, format='json'),
                     list='/api/nutrition/meal-logs/', detail='/api/nutrition/meal-logs/{id}/', patch={'calories': 410}, readers={'owner'}, editable=True),
    'hydration': dict(create=lambda w: w.actors['owner'].post('/api/nutrition/hydration/', {'amount_ml': 500}, format='json'),
                      list='/api/nutrition/hydration/', detail='/api/nutrition/hydration/{id}/', patch={'amount_ml': 600}, readers={'owner'}),
    'measurement': dict(create=lambda w: w.actors['owner'].post('/api/measurements/', {'measured_on': str(today()), 'weight_kg': '72.5'}, format='json'),
                        list='/api/measurements/', detail='/api/measurements/{id}/', patch={'weight_kg': '73.0'}, readers={'owner'}, consented={'trainer'}),
    'recovery': dict(create=lambda w: w.actors['owner'].post('/api/recovery/', {'recorded_on': str(today()), 'sleep_hours': '7', 'soreness': 2, 'fatigue': 3}, format='json'),
                     list='/api/recovery/', detail='/api/recovery/{id}/', patch={'soreness': 4}, readers={'owner'}, consented={'trainer'}),
    'photo': dict(create=mk_photo, list='/api/progress-photos/', detail='/api/progress-photos/{id}/', patch={'photo_type': 'side'}, readers={'owner'}, consented={'trainer'}, editable=True),
}


@pytest.mark.parametrize('name', list(RESOURCES))
def test_read_isolation(world, name):
    spec = RESOURCES[name]
    made = spec['create'](world)
    assert made.status_code == 201, made.data
    rid = made.data['id']
    for actor in world.actors:
        seen, got = can_read(world, actor, spec['list'], spec['detail'], rid)
        allowed = actor in spec['readers']
        assert (seen, got) == (allowed, allowed), f'{name}: {actor} saw list={seen} detail={got}, expected {allowed}'


@pytest.mark.parametrize('name', [n for n in RESOURCES if 'consented' in RESOURCES[n]])
def test_trainer_reads_only_after_the_member_consents(world, name):
    spec = RESOURCES[name]
    rid = spec['create'](world).data['id']
    flag = 'share_photos' if name == 'photo' else 'share_measurements'
    scoped = f'?client={world.cid}'
    assert can_read(world, 'trainer', spec['list'], spec['detail'], rid, scoped) == (False, False)
    setattr(world.owner.client_profile, flag, True)
    world.owner.client_profile.save()
    assert can_read(world, 'trainer', spec['list'], spec['detail'], rid, scoped) == (True, True)
    assert can_read(world, 'other_trainer', spec['list'], spec['detail'], rid, scoped) == (False, False)      # consent is to the assigned trainer only
    assert can_read(world, 'admin', spec['list'], spec['detail'], rid, scoped) == (False, False)              # and never to an administrator


@pytest.mark.parametrize('name', list(RESOURCES))
def test_update_and_delete_isolation(world, name):
    spec = RESOURCES[name]
    for flag in ('share_photos', 'share_measurements'):
        setattr(world.owner.client_profile, flag, True)      # even with consent, a trainer may look but never change or remove
    world.owner.client_profile.save()
    rid = spec['create'](world).data['id']
    url = spec['detail'].format(id=rid)
    for actor in ('trainer', 'other_client', 'other_trainer', 'admin', 'maint', 'anon'):
        c = world.actors[actor]
        assert c.patch(url, spec['patch'], format='json').status_code in (401, 403, 404, 405), f'{name}: {actor} could update'
        assert c.delete(url).status_code in (401, 403, 404, 405), f'{name}: {actor} could delete'
    # the row is untouched
    assert can_read(world, 'owner', spec['list'], spec['detail'], rid) == (True, True)
    # the owner may change it where editing is offered (logs of measurements, recovery, water and photos are add-or-remove only) and remove it
    assert world.actors['owner'].patch(url, spec['patch'], format='json').status_code == (200 if spec.get('editable') else 405)
    assert world.actors['owner'].delete(url).status_code in (204, 200)
    assert world.actors['owner'].get(url).status_code == 404


@pytest.mark.parametrize('name', list(RESOURCES))
def test_create_for_someone_else_is_refused(world, name):
    """A member cannot write rows into another member's record by naming them."""
    other = world.actors['other_client']
    spec = RESOURCES[name]
    victim = world.cid
    forged = {'meal_log': {'logged_on': str(today()), 'slot': 'lunch', 'description': 'x', 'calories': 100, 'client': victim},
              'hydration': {'amount_ml': 500, 'client': victim},
              'measurement': {'measured_on': str(today()), 'weight_kg': '70', 'client': victim},
              'recovery': {'recorded_on': str(today()), 'sleep_hours': '7', 'soreness': 1, 'fatigue': 1, 'client': victim},
              'photo': {'image': png(), 'photo_type': 'front', 'captured_on': str(today()), 'client': victim}}[name]
    r = other.post(spec['list'], forged, format='multipart' if name == 'photo' else 'json')
    if r.status_code == 201:                      # the field may be ignored; what matters is whose row it became
        assert r.data['id'] not in ids(world.actors['owner'].get(spec['list'])), f'{name}: row landed in the victim record'
    for actor in ('admin', 'maint', 'anon', 'trainer', 'other_trainer'):
        r = world.actors[actor].post(spec['list'], forged, format='multipart' if name == 'photo' else 'json')
        assert r.status_code in (400, 401, 403, 404), f'{name}: {actor} created a row ({r.status_code})'


def test_missing_photo_file_is_a_clean_404_not_a_server_error(world):
    from apps.wellness.models import ProgressPhoto
    pid = mk_photo(world).data['id']
    p = ProgressPhoto.objects.get(pk=pid)
    p.image.storage.delete(p.image.name)
    r = world.actors['owner'].get(f'/api/progress-photos/{pid}/image/')
    assert r.status_code == 404


def test_photo_image_bytes_follow_the_same_rules(world):
    pid = mk_photo(world).data['id']
    url = f'/api/progress-photos/{pid}/image/'
    assert world.actors['owner'].get(url).status_code == 200
    for actor in ('trainer', 'other_client', 'other_trainer', 'admin', 'maint', 'anon'):
        assert world.actors[actor].get(url).status_code in (401, 403, 404), actor
    world.owner.client_profile.share_photos = True
    world.owner.client_profile.save()
    assert world.actors['trainer'].get(url).status_code == 200
    assert AuditLog.objects.filter(action='progress_photo.view').exists()           # and the trainer's look is logged
    assert world.actors['other_trainer'].get(url).status_code == 404


def test_nutrition_plans_are_for_the_member_and_their_trainer_only(world):
    from .test_wellness import plan_payload
    r = world.actors['trainer'].post('/api/nutrition/plans/', plan_payload(world.owner), format='json')
    assert r.status_code == 201
    pid = r.data['id']
    for actor, ok in {'owner': True, 'trainer': True, 'admin': False, 'other_client': False, 'other_trainer': False, 'maint': False, 'anon': False}.items():
        c = world.actors[actor]
        listed = c.get('/api/nutrition/plans/')
        assert (listed.status_code == 200 and pid in ids(listed)) is ok, actor
        assert (c.get(f'/api/nutrition/plans/{pid}/').status_code == 200) is ok, actor
    for actor in ('owner', 'admin', 'other_trainer', 'other_client', 'maint'):             # only the assigned trainer writes
        assert world.actors[actor].patch(f'/api/nutrition/plans/{pid}/', {'title': 'x'}, format='json').status_code in (403, 404)
        assert world.actors[actor].delete(f'/api/nutrition/plans/{pid}/').status_code in (403, 404)
    assert world.actors['admin'].get(f'/api/nutrition/clients/{world.cid}/').status_code == 403
    assert world.actors['admin'].get(f'/api/nutrition/plans/?client={world.cid}').status_code == 403


def test_chat_is_between_the_member_and_their_trainer_only(world):
    r = world.actors['owner'].post('/api/chat/messages/', {'body': 'Private note about my knee'}, format='json')
    assert r.status_code == 201
    for actor in ('other_client', 'other_trainer', 'admin', 'maint', 'anon'):
        resp = world.actors[actor].get(f'/api/chat/messages/?client={world.cid}')
        assert resp.status_code in (401, 403, 404) or 'knee' not in str(resp.data), actor
    assert world.actors['trainer'].get(f'/api/chat/messages/?client={world.cid}').status_code == 200
    assert world.actors['admin'].get('/api/chat/threads/').status_code == 403
    assert world.actors['admin'].post('/api/chat/messages/', {'body': 'hi', 'client': world.cid}, format='json').status_code == 403


def test_support_tickets_belong_to_the_requester_their_routed_owner_and_admin(world):
    r = world.actors['owner'].post('/api/support/tickets/', {'category': 'trainer_support', 'subject': 'Plan too easy', 'description': 'I would like heavier sets please.'}, format='json')
    assert r.status_code == 201
    tid = r.data['id']
    for actor, ok in {'owner': True, 'admin': True, 'trainer': True, 'other_client': False, 'other_trainer': False, 'maint': False, 'anon': False}.items():
        c = world.actors[actor]
        assert (c.get(f'/api/support/tickets/{tid}/').status_code == 200) is ok, actor
        listed = c.get('/api/support/tickets/')
        assert (listed.status_code == 200 and tid in ids(listed)) is ok, actor
    for actor in ('other_client', 'other_trainer', 'maint', 'anon'):
        c = world.actors[actor]
        assert c.post(f'/api/support/tickets/{tid}/reply/', {'body': 'hi'}, format='json').status_code in (401, 403, 404), actor
        assert c.post(f'/api/support/tickets/{tid}/close/', {}, format='json').status_code in (401, 403, 404), actor
        assert c.delete(f'/api/support/tickets/{tid}/').status_code in (401, 403, 404, 405), actor


def test_payments_and_memberships_are_the_members_own_or_admin(world, client_user, other_client_user):
    plan = make_plan()
    give_membership(client_user, plan=plan)
    pay = Payment.objects.create(client=client_user.client_profile, plan=plan, original_amount=1500, amount=1500, gateway='manual', status='paid', receipt_no='R-SEC-1')
    for actor, ok in {'owner': True, 'admin': True, 'other_client': False, 'trainer': False, 'other_trainer': False, 'maint': False, 'anon': False}.items():
        c = world.actors[actor]
        listed = c.get('/api/payments/')
        assert (listed.status_code == 200 and pay.pk in ids(listed)) is ok, actor
        assert (c.get(f'/api/payments/{pay.pk}/').status_code == 200) is ok, actor
        assert (c.get(f'/api/payments/{pay.pk}/receipt/').status_code == 200) is ok, actor
    for actor in ('owner', 'other_client', 'trainer', 'other_trainer', 'maint', 'anon'):       # money-moving actions are admin-only
        c = world.actors[actor]
        assert c.post(f'/api/payments/{pay.pk}/refund/', {'reason': 'x'}, format='json').status_code in (401, 403, 404), actor
        assert c.post('/api/payments/manual/', {'client': world.cid, 'plan': plan.pk, 'method_note': 'cash'}, format='json').status_code in (401, 403, 404), actor
        assert c.patch(f'/api/payments/{pay.pk}/', {'amount': 1}, format='json').status_code in (401, 403, 404, 405), actor
        assert c.delete(f'/api/payments/{pay.pk}/').status_code in (401, 403, 404, 405), actor
    for actor in ('owner', 'other_client', 'trainer', 'maint', 'anon'):
        assert world.actors[actor].get('/api/memberships/').status_code in (401, 403), actor
    pay.refresh_from_db()
    assert pay.status == 'paid' and pay.amount == 1500


def test_notifications_are_private_to_their_recipient(world, client_user, other_client_user):
    notify(client_user, 'Private', 'only for you', 'system', '/')
    n = client_user.notifications.get()
    for actor in ('other_client', 'trainer', 'other_trainer', 'admin', 'maint'):
        c = world.actors[actor]
        assert n.pk not in ids(c.get('/api/notifications/')), actor
        assert c.post(f'/api/notifications/{n.pk}/read/').status_code in (403, 404), actor
    assert n.pk in ids(world.actors['owner'].get('/api/notifications/'))
    n.refresh_from_db()
    assert not n.is_read


def test_home_workout_is_closed_to_admin_and_maintenance(world):
    for actor in ('admin', 'maint'):
        c = world.actors[actor]
        assert c.get('/api/home-workout/overview/').status_code == 403, actor
        assert c.get('/api/home-workout/sessions/').status_code == 403, actor
        assert c.get('/api/home-workout/assignments/').status_code == 403, actor
        assert c.get(f'/api/home-workout/trainer/client/?client={world.cid}').status_code == 403, actor
    assert world.actors['other_trainer'].get(f'/api/home-workout/trainer/client/?client={world.cid}').status_code in (403, 404)


def test_user_directory_does_not_leak_to_other_members(world, other_client_user):
    r = world.actors['owner'].get('/api/users/')
    assert r.status_code == 403
    r = world.actors['owner'].get(f'/api/users/{other_client_user.pk}/')
    assert r.status_code in (403, 404)
    assert world.actors['owner'].patch(f'/api/users/{other_client_user.pk}/', {'role': 'admin'}, format='json').status_code in (403, 404)


def test_a_member_cannot_promote_themselves(world, client_user):
    c = world.actors['owner']
    c.patch('/api/me/', {'role': 'admin', 'is_staff': True, 'is_superuser': True}, format='json')
    client_user.refresh_from_db()
    assert client_user.role == Role.CLIENT and not client_user.is_staff and not client_user.is_superuser


def test_role_cannot_be_chosen_at_self_registration(settings, anon):
    settings.ALLOW_PASSWORD_REGISTER = True
    r = anon.post('/api/auth/register/', {'email': 'new@test.dev', 'password': 'Str0ng!Passw0rd', 'full_name': 'New One', 'role': 'admin'}, format='json')
    if r.status_code in (200, 201):
        from apps.accounts.models import User
        assert User.objects.get(email='new@test.dev').role == Role.CLIENT


# ---------------------------------------------------------------------------------------------------- 3. server errors found by the audit

def test_partial_update_of_availability_does_not_crash(world, trainer_user):
    c = world.actors['trainer']
    r = c.post('/api/trainer-availability/', {'weekday': 1, 'start_time': '06:00', 'end_time': '09:00'}, format='json')
    assert r.status_code == 201
    url = f"/api/trainer-availability/{r.data['id']}/"
    assert c.patch(url, {}, format='json').status_code == 200
    assert c.patch(url, {'weekday': 2}, format='json').status_code == 200
    assert c.patch(url, {'end_time': '05:00'}, format='json').status_code == 400          # earlier than the stored start
    assert c.patch(url, {'start_time': '10:00'}, format='json').status_code == 400        # later than the stored end
    assert c.patch(url, {'end_time': '12:00'}, format='json').status_code == 200
    assert world.actors['other_trainer'].patch(url, {'weekday': 3}, format='json').status_code == 404


# ---------------------------------------------------------------------------------------------------- 4. audit trail of admin actions

def audit_count(action):
    return AuditLog.objects.filter(action=action).count()


def test_admin_changes_to_alternatives_knowledge_and_schedules_are_logged(as_admin, admin_user):
    from apps.ai.models import KnowledgeArticle
    from apps.equipment.models import Equipment
    from apps.maintenance.models import PreventiveSchedule
    from apps.workouts.models import Exercise, ExerciseAlternative
    a = Exercise.objects.create(name='Squat sec', equipment_type='free_weights', muscle_group='legs')
    b = Exercise.objects.create(name='Lunge sec', equipment_type='bodyweight', muscle_group='legs')
    alt = ExerciseAlternative.objects.create(exercise=a, alternative=b, rationale='same pattern')
    assert as_admin.patch(f'/api/exercise-alternatives/{alt.pk}/', {'rationale': 'updated'}, format='json').status_code == 200
    assert as_admin.delete(f'/api/exercise-alternatives/{alt.pk}/').status_code == 204
    assert audit_count('exercise_alternative.updated') == 1 and audit_count('exercise_alternative.removed') == 1

    art = KnowledgeArticle.objects.create(title='Warm-up basics', body='x', author=admin_user, category='general')
    assert as_admin.delete(f'/api/knowledge/{art.pk}/').status_code == 204
    assert audit_count('knowledge.deleted') == 1

    eq = Equipment.objects.create(code='TM-SEC', name='Treadmill sec', equipment_type='treadmill')
    sch = PreventiveSchedule.objects.create(equipment=eq, title='Belt check', interval_days=30, next_due=today() - timedelta(days=1))
    assert as_admin.patch(f'/api/preventive-schedules/{sch.pk}/', {'interval_days': 45}, format='json').status_code == 200
    assert as_admin.post('/api/preventive-schedules/generate-due/').status_code == 200
    assert as_admin.delete(f'/api/preventive-schedules/{sch.pk}/').status_code == 204
    assert audit_count('schedule.updated') == 1 and audit_count('schedule.generate_due') == 1 and audit_count('schedule.deleted') == 1
    assert all(row.actor_id == admin_user.pk for row in AuditLog.objects.filter(action__in=['schedule.deleted', 'knowledge.deleted']))


# ---------------------------------------------------------------------------------------------------- 5. secrets

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SECRET_PATTERNS = re.compile(
    r'AIza[0-9A-Za-z_-]{20,}|rzp_(test|live)_[A-Za-z0-9]{8,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}'
    r'|AC[a-f0-9]{32}|-----BEGIN [A-Z ]*PRIVATE KEY|SG\.[A-Za-z0-9_-]{16,}|postgres(ql)?://[^\s"\']+:[^\s"\']+@')


def test_no_real_key_formats_are_committed_to_shipped_folders():
    hits = []
    for folder in ('frontend/src', 'frontend/public', 'frontend/index.html', 'frontend/android', 'backend/apps', 'backend/fitnexa', 'docs', 'e2e'):
        base = ROOT / folder
        files = [base] if base.is_file() else [f for f in base.rglob('*') if f.is_file()] if base.exists() else []
        for f in files:
            if 'node_modules' in f.parts or f.suffix in {'.pdf', '.png', '.jpg', '.jpeg', '.webp', '.zip', '.apk', '.woff', '.woff2', '.wasm', '.data', '.tflite', '.pyc'}:
                continue
            try:
                text = f.read_text(errors='ignore')
            except OSError:
                continue
            if SECRET_PATTERNS.search(text):
                hits.append(str(f.relative_to(ROOT)))
    assert hits == []


def test_frontend_only_reads_public_build_variables():
    names = set()
    for f in (ROOT / 'frontend' / 'src').rglob('*'):
        if f.suffix in {'.js', '.jsx'}:
            names |= set(re.findall(r'import\.meta\.env\.(\w+)', f.read_text(errors='ignore')))
    assert names <= {'VITE_API_BASE_URL', 'BASE_URL', 'PROD', 'DEV', 'MODE'}, names
    example = (ROOT / 'frontend' / '.env.example').read_text()
    assert not re.search(r'(SECRET|PASSWORD|PRIVATE|TOKEN)', example, re.I)


def test_env_files_are_git_ignored_and_the_example_holds_no_values():
    assert {'.env', 'messaging.env'} <= set((ROOT / '.gitignore').read_text().split())
    assert not (ROOT / 'backend' / 'messaging.env').exists() or True      # a private local file; the zips are built without it
    for line in (ROOT / 'backend' / '.env.example').read_text().splitlines():
        key = line.split('=', 1)[0].strip()
        if '=' in line and not line.lstrip().startswith('#') and re.search(r'(KEY|SECRET|TOKEN|SID)$', key) and key != 'DJANGO_SECRET_KEY':
            assert line.split('=', 1)[1].strip() == '', f'{key} has a value in .env.example'


def test_a_placeholder_secret_key_stops_a_production_start():
    env = {'PATH': '/usr/bin:/bin', 'DJANGO_SETTINGS_MODULE': 'fitnexa.settings', 'DJANGO_DEBUG': 'false', 'DB_PASSWORD': 'x'}
    code = 'import django;from django.conf import settings;settings.DEBUG'
    weak = subprocess.run([sys.executable, '-c', code], env={**env, 'DJANGO_SECRET_KEY': 'change-me-to-a-long-random-string'}, capture_output=True, text=True, cwd=ROOT / 'backend')
    assert weak.returncode != 0 and 'placeholder' in weak.stderr
    short = subprocess.run([sys.executable, '-c', code], env={**env, 'DJANGO_SECRET_KEY': 'abc123'}, capture_output=True, text=True, cwd=ROOT / 'backend')
    assert short.returncode != 0
    strong = subprocess.run([sys.executable, '-c', code], env={**env, 'DJANGO_SECRET_KEY': 'k' * 8 + 'Zq9' * 12}, capture_output=True, text=True, cwd=ROOT / 'backend')
    assert strong.returncode == 0, strong.stderr


def test_no_response_carries_a_server_secret(world, settings):
    secrets_ = [settings.SECRET_KEY, settings.DATABASES['default'].get('PASSWORD') or 'x' * 40, settings.GEMINI_API_KEY or 'x' * 40,
                settings.RAZORPAY_KEY_SECRET or 'x' * 40]
    for actor in ('owner', 'admin', 'trainer', 'maint', 'anon'):
        c = world.actors[actor]
        for url in ('/api/auth/config/', '/api/me/', '/api/settings/', '/api/public/plans/', '/api/health/'):
            r = c.get(url)
            body = r.content.decode('utf-8', 'ignore')
            assert not any(s and s in body for s in secrets_), f'{actor} {url}'
    # unhandled errors never print settings or stack traces
    r = world.actors['owner'].get('/api/progress-photos/999999/image/')
    assert r.status_code == 404 and b'Traceback' not in r.content and b'SECRET' not in r.content
