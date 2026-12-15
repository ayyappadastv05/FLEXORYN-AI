from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import TrainerAvailability
from apps.audit.models import AuditLog
from apps.core.utils import today
from apps.equipment.models import Equipment, EquipmentUsage
from apps.notifications.models import Notification
from apps.workouts import library
from apps.workouts.models import AdaptationProposal, Exercise, WorkoutExercise, WorkoutPlan, WorkoutPlanRevision

from .conftest import client_for, make_user
from .factories import make_equipment

pytestmark = pytest.mark.django_db


@pytest.fixture
def lib(db):
    library.load_library()


def ex(name):
    return Exercise.objects.get(name=name)


@pytest.fixture
def gym(lib):
    """A small but realistic inventory covering most exercise types."""
    types = ['treadmill', 'stationary_bike', 'elliptical', 'dumbbells', 'bench_press', 'chest_press', 'leg_press', 'lat_pulldown', 'seated_row', 'cable_machine',
             'kettlebell', 'squat_rack', 'pull_up_bar', 'shoulder_press', 'barbell', 'incline_bench', 'leg_extension', 'leg_curl', 'smith_machine', 'pec_deck']
    return {t: make_equipment(f'{t[:3].upper()}-{i}', t.replace('_', ' ').title(), t) for i, t in enumerate(types)}


def new_plan(c, client_user, *names, title='Strength block', day=1):
    items = [{'exercise': ex(n).pk, 'day': day, 'order': i + 1, 'sets': 3, 'reps': '10'} for i, n in enumerate(names)]
    r = c.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': title, 'items': items}, format='json')
    assert r.status_code == 201, r.data
    return r.data


def active_plan(c, client_user, *names, **kw):
    p = new_plan(c, client_user, *names, **kw)
    assert c.post(f'/api/workout-plans/{p["id"]}/activate/').status_code == 200
    return p


# ------------------------------------------------------------------ exercises

def test_exercise_library_loaded_and_idempotent(lib):
    n = Exercise.objects.count()
    assert n >= 50
    made, pairs = library.load_library()
    assert made == 0 and pairs == 0 and Exercise.objects.count() == n
    assert not any(e.video_url for e in Exercise.objects.all())  # the system never invents demo links


def test_exercise_permissions_and_validation(as_client, as_trainer, as_maint, as_admin, lib):
    assert as_client.get('/api/exercises/').status_code == 200 and as_trainer.get('/api/exercises/').status_code == 200
    assert as_maint.get('/api/exercises/').status_code == 403
    body = {'name': 'Landmine Press', 'muscle_group': 'shoulders', 'equipment_type': 'barbell', 'difficulty': 'intermediate', 'stress_tags': ['shoulder']}
    assert as_client.post('/api/exercises/', body, format='json').status_code == 403
    assert as_trainer.post('/api/exercises/', body, format='json').status_code == 201
    assert as_trainer.post('/api/exercises/', {**body, 'name': 'X', 'stress_tags': ['elbows']}, format='json').status_code == 400
    assert as_trainer.post('/api/exercises/', {**body, 'name': 'Y', 'video_url': 'javascript:alert(1)'}, format='json').status_code == 400
    assert as_trainer.delete(f'/api/exercises/{ex("Landmine Press").pk}/').status_code == 403
    assert as_admin.delete(f'/api/exercises/{ex("Landmine Press").pk}/').status_code == 204


def test_exercise_availability_follows_equipment_status(as_client, as_maint, gym):
    pid = ex('Treadmill Walk or Jog').pk
    assert as_client.get(f'/api/exercises/{pid}/').data['available'] is True
    as_maint.post(f'/api/equipment/{gym["treadmill"].pk}/set-status/', {'status': 'under_repair', 'reason': 'Belt'}, format='json')
    assert as_client.get(f'/api/exercises/{pid}/').data['available'] is False
    names = [e['name'] for e in as_client.get('/api/exercises/?available=1&page_size=500').data['results']]
    assert 'Treadmill Walk or Jog' not in names and 'Push-ups' in names


def test_alternatives_endpoint_respects_availability_and_restrictions(as_client, as_maint, as_trainer, client_user, gym):
    as_maint.post(f'/api/equipment/{gym["stationary_bike"].pk}/set-status/', {'status': 'unavailable', 'reason': 'Pedal'}, format='json')
    rows = as_client.get(f'/api/exercises/{ex("Treadmill Walk or Jog").pk}/alternatives/').data
    assert [r['name'] for r in rows] == ['Elliptical Trainer', 'Jumping Jacks']
    client_user.client_profile.restriction_tags = ['knee']; client_user.client_profile.save()
    rows = as_client.get(f'/api/exercises/{ex("Treadmill Walk or Jog").pk}/alternatives/').data
    assert [r['name'] for r in rows] == ['Elliptical Trainer']  # jumping jacks load the knee


# ------------------------------------------------------------------ plans

def test_plan_access_rules(as_trainer, as_client, as_maint, as_admin, client_user, other_client_user, trainer2_user, gym):
    p = new_plan(as_trainer, client_user, 'Push-ups', 'Plank')
    assert p['status'] == 'draft' and p['version'] == 1 and p['trainer_name'] == 'Tara Trainer'
    # a draft is invisible to the client until the trainer activates it
    assert as_client.get('/api/workout-plans/').data['results'] == []
    assert as_client.get(f'/api/workout-plans/{p["id"]}/').status_code == 404
    as_trainer.post(f'/api/workout-plans/{p["id"]}/activate/')
    assert [x['id'] for x in as_client.get('/api/workout-plans/').data['results']] == [p['id']]
    # other people
    other_trainer = client_for(trainer2_user)
    assert other_trainer.get(f'/api/workout-plans/{p["id"]}/').status_code == 404
    assert client_for(other_client_user).get(f'/api/workout-plans/{p["id"]}/').status_code == 404
    assert as_maint.get('/api/workout-plans/').status_code == 403
    assert as_admin.get(f'/api/workout-plans/{p["id"]}/').status_code == 200
    # writes
    assert as_client.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': 'mine'}, format='json').status_code == 403
    assert as_client.post(f'/api/workout-plans/{p["id"]}/items/', {'exercise': ex('Plank').pk, 'day': 2}, format='json').status_code == 403
    r = other_trainer.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': 'steal'}, format='json')
    assert r.status_code == 403  # not their client


def test_restrictions_block_unsafe_exercises(as_trainer, client_user, gym):
    as_trainer.patch(f'/api/clients/{client_user.client_profile.pk}/', {'restriction_tags': ['knee']}, format='json')
    r = as_trainer.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': 'x', 'items': [{'exercise': ex('Leg Press').pk, 'day': 1}]}, format='json')
    assert r.status_code == 400 and 'knee' in r.data['detail']
    p = new_plan(as_trainer, client_user, 'Glute Bridge')
    assert as_trainer.post(f'/api/workout-plans/{p["id"]}/items/', {'exercise': ex('Barbell Back Squat').pk, 'day': 1}, format='json').status_code == 400


def test_item_validation(as_trainer, client_user, gym):
    p = new_plan(as_trainer, client_user, 'Push-ups')
    for bad in ({'reps': 'lots'}, {'sets': 0}, {'sets': 99}, {'day': 9}, {'day': 0}):
        r = as_trainer.post(f'/api/workout-plans/{p["id"]}/items/', {'exercise': ex('Plank').pk, 'day': 1, **bad}, format='json')
        assert r.status_code == 400, bad
    for ok in ('10', '8-12', '30s', '20 min'):
        assert as_trainer.post(f'/api/workout-plans/{p["id"]}/items/', {'exercise': ex('Plank').pk, 'day': 1, 'reps': ok}, format='json').status_code == 201


def test_activation_archives_previous_and_records_revisions(as_trainer, as_client, client_user, gym):
    a = active_plan(as_trainer, client_user, 'Push-ups', title='Block A')
    b = active_plan(as_trainer, client_user, 'Plank', title='Block B')
    assert WorkoutPlan.objects.get(pk=a['id']).status == 'archived' and WorkoutPlan.objects.get(pk=b['id']).status == 'active'
    assert Notification.objects.filter(user=client_user, title='New workout plan').count() == 2
    empty = as_trainer.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': 'empty'}, format='json').data
    assert as_trainer.post(f'/api/workout-plans/{empty["id"]}/activate/').status_code == 400


def test_edits_to_active_plan_bump_version_and_notify(as_trainer, as_client, client_user, gym):
    p = active_plan(as_trainer, client_user, 'Push-ups', 'Plank')
    assert as_trainer.post(f'/api/workout-plans/{p["id"]}/items/', {'exercise': ex('Dead Bug').pk, 'day': 1}, format='json').status_code == 201
    item = WorkoutExercise.objects.filter(plan_id=p['id'], exercise__name='Plank').get()
    assert as_trainer.patch(f'/api/workout-plans/{p["id"]}/items/{item.pk}/', {'sets': 4}, format='json').status_code == 200
    assert as_trainer.delete(f'/api/workout-plans/{p["id"]}/items/{item.pk}/').status_code == 204
    plan = WorkoutPlan.objects.get(pk=p['id'])
    assert plan.version == 4 and list(plan.revisions.values_list('version', flat=True).order_by('version')) == [1, 2, 3, 4]
    assert Notification.objects.filter(user=client_user, title='Your workout plan was updated').count() >= 2
    revs = as_client.get(f'/api/workout-plans/{p["id"]}/revisions/').data
    assert len(revs) == 4 and 'snapshot' not in revs[0]
    assert 'snapshot' in as_trainer.get(f'/api/workout-plans/{p["id"]}/revisions/').data[0]


def test_only_drafts_can_be_deleted(as_trainer, client_user, gym):
    d = new_plan(as_trainer, client_user, 'Plank')
    a = active_plan(as_trainer, client_user, 'Push-ups')
    assert as_trainer.delete(f'/api/workout-plans/{a["id"]}/').status_code == 400
    assert as_trainer.delete(f'/api/workout-plans/{d["id"]}/').status_code == 204


def test_plan_edit_whitelist(as_trainer, client_user, gym):
    p = new_plan(as_trainer, client_user, 'Plank')
    assert as_trainer.patch(f'/api/workout-plans/{p["id"]}/', {'status': 'active'}, format='json').status_code == 400
    assert as_trainer.patch(f'/api/workout-plans/{p["id"]}/', {'version': 50}, format='json').status_code == 400
    assert as_trainer.patch(f'/api/workout-plans/{p["id"]}/', {'title': 'Renamed'}, format='json').data['title'] == 'Renamed'


# ------------------------------------------------------------------ AI-assisted draft

def test_draft_is_rule_based_labelled_and_a_draft(as_trainer, as_client, client_user, gym):
    r = as_trainer.post('/api/workout-plans/generate-draft/', {'client': client_user.client_profile.pk, 'days_per_week': 4}, format='json')
    assert r.status_code == 201 and r.data['ai_generated'] is True and r.data['status'] == 'draft' and 'trainer must review' in r.data['disclaimer'].lower()
    days = {i['day'] for i in r.data['items']}
    assert days == {1, 2, 3, 4} and all(i['sets'] >= 1 for i in r.data['items'])
    assert as_client.get('/api/workout-plans/').data['results'] == []


def test_draft_respects_restrictions_equipment_and_level(as_trainer, as_maint, client_user, gym):
    client_user.client_profile.restriction_tags = ['knee', 'shoulder']
    client_user.client_profile.experience_level = 'beginner'
    client_user.client_profile.save()
    as_maint.post(f'/api/equipment/{gym["dumbbells"].pk}/set-status/', {'status': 'under_repair', 'reason': 'x'}, format='json')
    r = as_trainer.post('/api/workout-plans/generate-draft/', {'client': client_user.client_profile.pk, 'days_per_week': 5}, format='json')
    assert r.status_code == 201
    for item in r.data['items']:
        e = Exercise.objects.get(pk=item['exercise'])
        assert not set(e.stress_tags) & {'knee', 'shoulder'}, e.name
        assert e.equipment_type != 'dumbbells' and e.difficulty == 'beginner'
        assert item['sets'] <= 3


def test_draft_for_weight_loss_adds_cardio(as_trainer, client_user, gym):
    client_user.client_profile.goal = 'weight_loss'; client_user.client_profile.save()
    r = as_trainer.post('/api/workout-plans/generate-draft/', {'client': client_user.client_profile.pk, 'days_per_week': 3}, format='json')
    assert all(any(Exercise.objects.get(pk=i['exercise']).muscle_group == 'cardio' for i in r.data['items'] if i['day'] == d) for d in (1, 2, 3))


def test_draft_refuses_other_trainers_clients_and_empty_pool(as_trainer, trainer2_user, client_user, other_client_user, db):
    assert as_trainer.post('/api/workout-plans/generate-draft/', {'client': other_client_user.client_profile.pk}, format='json').status_code == 403
    r = as_trainer.post('/api/workout-plans/generate-draft/', {'client': client_user.client_profile.pk}, format='json')
    assert r.status_code == 400  # empty library: honest error, nothing invented


# ------------------------------------------------------------------ adaptation (the whole point)

def break_machine(c, eq, status='under_repair', reason='Belt snapped'):
    assert c.post(f'/api/equipment/{eq.pk}/set-status/', {'status': status, 'reason': reason}, format='json').status_code == 200


def test_machine_breakdown_creates_a_proposal_not_a_plan_change(as_trainer, as_maint, as_client, client_user, trainer_user, gym):
    p = active_plan(as_trainer, client_user, 'Treadmill Walk or Jog', 'Push-ups', 'Plank')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get()
    assert prop.status == 'pending' and prop.plan_id == p['id'] and prop.items.count() == 1
    item = prop.items.get()
    names = [c['name'] for c in item.candidates]
    assert names[:2] == ['Stationary Bike', 'Elliptical Trainer'] and all(c['reasons'] for c in item.candidates)
    assert item.suggested_exercise.name == 'Stationary Bike' and item.original_exercise.name == 'Treadmill Walk or Jog'
    assert Notification.objects.filter(user=trainer_user, category='adaptation').exists()
    plan = WorkoutPlan.objects.get(pk=p['id'])
    assert plan.version == 1 and plan.items.filter(exercise__name='Treadmill Walk or Jog').exists()  # untouched
    assert not Notification.objects.filter(user=client_user, title='Your workout plan was adjusted').exists()
    assert AuditLog.objects.filter(action='adaptation.proposed').exists()


def test_trainer_approves_plan_is_revised_client_told(as_trainer, as_maint, as_client, client_user, gym):
    p = active_plan(as_trainer, client_user, 'Treadmill Walk or Jog', 'Push-ups')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get()
    r = as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve', 'note': 'Bike is fine'}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'approved' and r.data['resulting_version'] == 2 and r.data['decided_by_name'] == 'Tara Trainer'
    plan = WorkoutPlan.objects.get(pk=p['id'])
    changed = plan.items.get(day=1, order=1)
    assert changed.exercise.name == 'Stationary Bike' and changed.original_exercise.name == 'Treadmill Walk or Jog' and 'while' in changed.notes
    rev = WorkoutPlanRevision.objects.get(plan=plan, version=2)
    assert 'Treadmill Walk or Jog → Stationary Bike' in rev.reason and any(i['exercise'] == 'Stationary Bike' for i in rev.snapshot['items'])
    assert WorkoutPlanRevision.objects.get(plan=plan, version=1).snapshot['items'][0]['exercise'] == 'Treadmill Walk or Jog'  # history is immutable
    n = Notification.objects.get(user=client_user, title='Your workout plan was adjusted')
    assert 'Stationary Bike' in n.message
    assert as_client.get(f'/api/workout-plans/{p["id"]}/').data['items'][0]['original_exercise_name'] == 'Treadmill Walk or Jog'
    assert as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 400
    assert AuditLog.objects.filter(action='adaptation.approve').exists()


def test_trainer_modifies_choice(as_trainer, as_maint, client_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get()
    item = prop.items.get()
    r = as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'modify', 'items': [{'item': item.pk, 'action': 'substitute', 'exercise': ex('Elliptical Trainer').pk}]}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'modified' and r.data['items'][0]['final_name'] == 'Elliptical Trainer'
    assert WorkoutExercise.objects.get().exercise.name == 'Elliptical Trainer'


def test_modify_cannot_pick_unavailable_or_restricted(as_trainer, as_maint, client_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get(); item = prop.items.get()
    body = lambda name: {'decision': 'modify', 'items': [{'item': item.pk, 'action': 'substitute', 'exercise': ex(name).pk}]}
    break_machine(as_maint, gym['elliptical'], 'unavailable', 'Display dead')
    assert as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', body('Elliptical Trainer'), format='json').status_code == 400
    client_user.client_profile.restriction_tags = ['knee']; client_user.client_profile.save()
    assert as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', body('Jumping Jacks'), format='json').status_code == 400
    assert as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'modify'}, format='json').status_code == 400
    assert AdaptationProposal.objects.get().status == 'pending' and WorkoutExercise.objects.get().exercise.name == 'Treadmill Walk or Jog'  # failed attempts changed nothing


def test_reject_leaves_plan_and_tells_client(as_trainer, as_maint, client_user, gym):
    p = active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get()
    as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'reject', 'note': 'Will handle in person'}, format='json')
    assert AdaptationProposal.objects.get().status == 'rejected' and WorkoutPlan.objects.get(pk=p['id']).version == 1
    assert WorkoutExercise.objects.get().exercise.name == 'Treadmill Walk or Jog'
    assert Notification.objects.filter(user=client_user, message__contains='has not changed').exists()


def test_no_proposal_when_another_unit_is_usable(as_trainer, as_maint, client_user, gym):
    make_equipment('TM-99', 'Treadmill 2', 'treadmill')
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    assert AdaptationProposal.objects.count() == 0
    break_machine(as_maint, Equipment.objects.get(code='TM-99'))
    assert AdaptationProposal.objects.count() == 1  # now the last unit is down


def test_limited_status_still_counts_as_a_usable_unit(as_trainer, as_maint, client_user, gym):
    spare = make_equipment('TM-99', 'Treadmill 2', 'treadmill', status='maintenance_required')
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    assert AdaptationProposal.objects.count() == 0


def test_only_trigger_statuses_start_adaptation(as_trainer, as_maint, as_admin, client_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'], 'under_inspection', 'Quick check')
    break_machine(as_maint, gym['treadmill'], 'maintenance_required', 'Noise')
    assert AdaptationProposal.objects.count() == 0
    as_admin.patch('/api/admin/settings/adaptation_trigger_statuses/', {'value': ['under_inspection', 'under_repair', 'unavailable', 'retired']}, format='json')
    break_machine(as_maint, gym['treadmill'], 'under_inspection', 'Check again')
    assert AdaptationProposal.objects.count() == 1


def test_only_affected_active_plans_get_proposals(as_trainer, as_maint, client_user, other_client_user, trainer2_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    new_plan(as_trainer, client_user, 'Treadmill Walk or Jog', title='Draft with treadmill')     # draft, not affected
    active_plan(client_for(trainer2_user), other_client_user, 'Push-ups')                           # active, no treadmill
    break_machine(as_maint, gym['treadmill'])
    assert [p.plan.client_id for p in AdaptationProposal.objects.all()] == [client_user.client_profile.pk]


def test_candidates_exclude_restricted_unavailable_and_unrelated(as_trainer, as_maint, client_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    client_user.client_profile.restriction_tags = ['knee']; client_user.client_profile.save()  # restriction added after the plan was written
    break_machine(as_maint, gym['stationary_bike'], 'unavailable', 'Pedal')
    break_machine(as_maint, gym['treadmill'])
    names = [c['name'] for c in AdaptationProposal.objects.get().items.get().candidates]
    assert names == ['Elliptical Trainer']  # no jumping jacks (knee), no bike (down), no strength moves (unrelated)


def test_no_alternative_is_reported_honestly(as_trainer, as_maint, client_user, gym):
    for t in ('stationary_bike', 'elliptical'):
        break_machine(as_maint, gym[t], 'unavailable', 'Down')
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    client_user.client_profile.restriction_tags = ['knee', 'ankle']; client_user.client_profile.save()
    break_machine(as_maint, gym['treadmill'])
    item = AdaptationProposal.objects.get().items.get()
    assert item.candidates == [] and item.suggested_exercise is None
    prop = item.proposal
    as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json')
    assert WorkoutExercise.objects.get().exercise.name == 'Treadmill Walk or Jog'  # nothing invented, left as it was


def test_remove_action_keeps_the_audit_record(as_trainer, as_maint, client_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog', 'Plank')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get(); item = prop.items.get()
    r = as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'modify', 'items': [{'item': item.pk, 'action': 'remove'}]}, format='json')
    assert r.status_code == 200 and r.data['items'][0]['final_action'] == 'remove' and r.data['items'][0]['original_name'] == 'Treadmill Walk or Jog'
    assert [i.exercise.name for i in WorkoutExercise.objects.all()] == ['Plank']


def test_only_the_clients_trainer_or_admin_can_decide(as_trainer, as_maint, as_client, as_admin, client_user, trainer2_user, gym):
    active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get()
    other = client_for(trainer2_user)
    assert other.get(f'/api/adaptations/{prop.pk}/').status_code == 404
    assert other.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 404
    assert as_client.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 403
    assert as_maint.get('/api/adaptations/').status_code == 403
    assert as_admin.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 200


def test_restoring_machine_supersedes_pending_and_offers_revert(as_trainer, as_maint, client_user, trainer_user, gym):
    p = active_plan(as_trainer, client_user, 'Treadmill Walk or Jog')
    break_machine(as_maint, gym['treadmill'])
    prop = AdaptationProposal.objects.get()
    as_maint.post(f'/api/equipment/{gym["treadmill"].pk}/set-status/', {'status': 'repaired', 'reason': 'Belt replaced'}, format='json')
    prop.refresh_from_db()
    assert prop.status == 'superseded'
    assert as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 400
    # second cycle: approve, then machine returns, trainer is told and can revert
    break_machine(as_maint, gym['treadmill'], 'under_repair', 'Again')
    prop2 = AdaptationProposal.objects.get(status='pending')
    as_trainer.post(f'/api/adaptations/{prop2.pk}/decide/', {'decision': 'approve'}, format='json')
    assert as_trainer.post(f'/api/workout-plans/{p["id"]}/restore-original/').status_code == 400  # still broken
    as_maint.post(f'/api/equipment/{gym["treadmill"].pk}/set-status/', {'status': 'operational', 'reason': 'Fixed'}, format='json')
    assert Notification.objects.filter(user=trainer_user, title__contains='is back', category='adaptation').exists()
    r = as_trainer.post(f'/api/workout-plans/{p["id"]}/restore-original/')
    assert r.status_code == 200 and 'Stationary Bike → Treadmill Walk or Jog' in r.data['restored'][0]
    assert WorkoutExercise.objects.get().exercise.name == 'Treadmill Walk or Jog' and WorkoutPlan.objects.get(pk=p['id']).version == 3


# ------------------------------------------------------------------ progress, recovery, measurements

def test_progress_logging_rules(as_client, as_trainer, trainer2_user, client_user, other_client_user, gym):
    p = active_plan(as_trainer, client_user, 'Push-ups')
    item = WorkoutExercise.objects.get()
    r = as_client.post('/api/workout-progress/', {'plan_item': item.pk, 'logged_on': str(today()), 'sets_done': 3, 'reps_done': 12, 'effort': 7}, format='json')
    assert r.status_code == 201 and r.data['exercise_name'] == 'Push-ups'
    assert as_client.post('/api/workout-progress/', {'exercise': ex('Plank').pk, 'logged_on': str(today() + timedelta(days=1))}, format='json').status_code == 400
    assert as_client.post('/api/workout-progress/', {'exercise': ex('Plank').pk, 'logged_on': str(today() - timedelta(days=90))}, format='json').status_code == 400
    assert as_client.post('/api/workout-progress/', {'logged_on': str(today())}, format='json').status_code == 400
    assert as_client.post('/api/workout-progress/', {'exercise': ex('Plank').pk, 'logged_on': str(today()), 'effort': 11}, format='json').status_code == 400
    stranger = client_for(other_client_user)
    assert stranger.post('/api/workout-progress/', {'plan_item': item.pk, 'logged_on': str(today())}, format='json').status_code == 400
    assert as_trainer.post('/api/workout-progress/', {'plan_item': item.pk, 'logged_on': str(today())}, format='json').status_code == 403
    assert len(as_trainer.get('/api/workout-progress/').data['results']) == 1
    assert client_for(trainer2_user).get('/api/workout-progress/').data['results'] == []
    assert stranger.get('/api/workout-progress/').data['results'] == []


def test_progress_with_machine_creates_usage_record(as_client, gym):
    r = as_client.post('/api/workout-progress/', {'exercise': ex('Treadmill Walk or Jog').pk, 'equipment': gym['treadmill'].pk, 'duration_minutes': 25, 'logged_on': str(today())}, format='json')
    assert r.status_code == 201
    u = EquipmentUsage.objects.get()
    assert u.minutes == 25 and u.source == 'workout' and u.equipment_id == gym['treadmill'].pk


def test_progress_summary_streak_from_real_logs(as_client, as_trainer, client_user, gym):
    for back in (0, 1, 2, 4):
        as_client.post('/api/workout-progress/', {'exercise': ex('Plank').pk, 'logged_on': str(today() - timedelta(days=back)), 'sets_done': 3, 'reps_done': 10, 'weight_kg': '20'}, format='json')
    d = as_client.get('/api/workout-progress/summary/').data
    assert d['streak_days'] == 3 and d['active_days_30'] == 4 and d['exercises_logged_30'] == 4 and d['volume_kg_30'] == 2400
    assert as_trainer.get('/api/workout-progress/summary/').status_code == 400
    assert as_trainer.get(f'/api/workout-progress/summary/?client={client_user.client_profile.pk}').data['streak_days'] == 3


def test_recovery_logging_guidance_and_consent(as_client, as_trainer, as_admin, client_user, gym):
    r = as_client.post('/api/recovery/', {'recorded_on': str(today()), 'sleep_hours': '8', 'soreness': 1, 'fatigue': 1}, format='json')
    assert r.status_code == 201 and r.data['guidance']['level'] == 'go'
    again = as_client.post('/api/recovery/', {'recorded_on': str(today()), 'sleep_hours': '5', 'soreness': 4, 'fatigue': 4}, format='json')
    assert again.status_code == 200 and again.data['guidance']['level'] == 'easy'  # same day updates, no duplicates
    from apps.workouts.models import RecoveryRecord
    assert RecoveryRecord.objects.count() == 1
    assert as_client.get('/api/recovery/today/').data['recorded'] is True
    assert as_trainer.get('/api/recovery/').data['results'] == []          # no consent yet
    assert as_admin.get('/api/recovery/').status_code == 403               # admins do not see health logs
    client_user.client_profile.share_measurements = True; client_user.client_profile.save()
    assert len(as_trainer.get('/api/recovery/').data['results']) == 1
    assert as_trainer.post('/api/recovery/', {'recorded_on': str(today()), 'sleep_hours': '8', 'soreness': 1, 'fatigue': 1}, format='json').status_code == 403


def test_recovery_red_flags_and_streak(as_client):
    r = as_client.post('/api/recovery/', {'recorded_on': str(today()), 'sleep_hours': '8', 'soreness': 1, 'fatigue': 1, 'notes': 'felt dizzy on the stairs'}, format='json')
    assert r.data['guidance']['level'] == 'stop' and 'doctor' in r.data['guidance']['message']
    for back in (3, 2, 1):
        as_client.post('/api/recovery/', {'recorded_on': str(today() - timedelta(days=back)), 'sleep_hours': '7', 'soreness': 2, 'fatigue': 5}, format='json')
    assert as_client.post('/api/recovery/', {'recorded_on': str(today() + timedelta(days=1)), 'sleep_hours': '7', 'soreness': 2, 'fatigue': 2}, format='json').status_code == 400
    assert as_client.post('/api/recovery/', {'recorded_on': str(today() - timedelta(days=5)), 'sleep_hours': '30', 'soreness': 2, 'fatigue': 2}, format='json').status_code == 400
    assert as_client.post('/api/recovery/', {'recorded_on': str(today() - timedelta(days=6)), 'sleep_hours': '7', 'soreness': 9, 'fatigue': 2}, format='json').status_code == 400
    from apps.workouts.models import RecoveryRecord
    from apps.workouts.recovery import guidance_for
    last = RecoveryRecord.objects.get(recorded_on=today() - timedelta(days=1))
    prev = RecoveryRecord.objects.filter(recorded_on__lt=last.recorded_on).order_by('-recorded_on')[:2]
    assert guidance_for(last, prev)['level'] == 'rest'


def test_measurements_private_with_consent_and_sync_weight(as_client, as_trainer, as_admin, client_user):
    r = as_client.post('/api/measurements/', {'measured_on': str(today()), 'weight_kg': '72.5', 'waist_cm': '80'}, format='json')
    assert r.status_code == 201
    client_user.client_profile.refresh_from_db()
    assert str(client_user.client_profile.weight_kg) == '72.5'
    assert as_client.post('/api/measurements/', {'measured_on': str(today())}, format='json').status_code == 400
    assert as_client.post('/api/measurements/', {'measured_on': str(today()), 'weight_kg': '10'}, format='json').status_code == 400
    assert as_trainer.get('/api/measurements/').data['results'] == [] and as_admin.get('/api/measurements/').status_code == 403
    as_client.post('/api/measurements/', {'measured_on': str(today() - timedelta(days=30)), 'weight_kg': '75'}, format='json')
    assert as_client.get('/api/measurements/trend/').data['weight_change_kg'] == -2.5
    client_user.client_profile.share_measurements = True; client_user.client_profile.save()
    assert len(as_trainer.get('/api/measurements/').data['results']) == 2


# ------------------------------------------------------------------ scheduling and feedback

def next_slot(hours=24, length=1):
    start = (timezone.now() + timedelta(hours=hours)).replace(minute=0, second=0, microsecond=0)
    return {'starts_at': start.isoformat(), 'ends_at': (start + timedelta(hours=length)).isoformat()}


def test_session_booking_clash_cancel_complete(as_client, as_trainer, trainer_user, client_user, other_client_user, trainer2_user):
    slot = next_slot()
    r = as_client.post('/api/sessions/', {**slot, 'title': 'Form check'}, format='json')
    assert r.status_code == 201 and r.data['trainer_name'] == 'Tara Trainer' and r.data['status'] == 'scheduled'
    assert Notification.objects.filter(user=trainer_user, title='New session booked').exists()
    assert as_client.post('/api/sessions/', slot, format='json').status_code == 400  # clash
    assert as_client.post('/api/sessions/', {'starts_at': (timezone.now() - timedelta(hours=2)).isoformat(), 'ends_at': (timezone.now() - timedelta(hours=1)).isoformat()}, format='json').status_code == 400
    assert as_client.post('/api/sessions/', {**next_slot(48, 9)}, format='json').status_code == 400  # too long
    assert as_client.post(f'/api/sessions/{r.data["id"]}/complete/').status_code == 403
    assert client_for(other_client_user).get(f'/api/sessions/{r.data["id"]}/').status_code == 404
    assert client_for(trainer2_user).get('/api/sessions/').data['results'] == []
    assert as_trainer.post(f'/api/sessions/{r.data["id"]}/complete/').data['status'] == 'completed'
    assert as_trainer.post(f'/api/sessions/{r.data["id"]}/cancel/').status_code == 400
    r2 = as_trainer.post('/api/sessions/', {**next_slot(72), 'client': client_user.client_profile.pk}, format='json')
    assert r2.status_code == 201
    assert as_trainer.post('/api/sessions/', {**next_slot(96), 'client': other_client_user.client_profile.pk}, format='json').status_code == 403
    assert as_client.post(f'/api/sessions/{r2.data["id"]}/cancel/').data['status'] == 'cancelled'


def test_session_must_fit_trainer_availability(as_client, trainer_user):
    slot = next_slot(30)
    start = timezone.localtime(__import__('datetime').datetime.fromisoformat(slot['starts_at']))
    TrainerAvailability.objects.create(trainer=trainer_user.trainer_profile, weekday=(start.weekday() + 1) % 7, start_time='09:00', end_time='17:00')
    assert as_client.post('/api/sessions/', slot, format='json').status_code == 400
    TrainerAvailability.objects.create(trainer=trainer_user.trainer_profile, weekday=start.weekday(), start_time='00:00', end_time='23:59')
    assert as_client.post('/api/sessions/', slot, format='json').status_code == 201


def test_client_without_trainer_cannot_book(other_client_user, client_user):
    c = make_user('solo@test.dev', 'client', 'Solo Client')
    r = client_for(c).post('/api/sessions/', next_slot(), format='json')
    assert r.status_code == 400 and 'trainer' in r.data['detail']


def test_availability_management(as_trainer, as_client, trainer2_user, trainer_user):
    r = as_trainer.post('/api/trainer-availability/', {'weekday': 0, 'start_time': '06:00', 'end_time': '12:00'}, format='json')
    assert r.status_code == 201
    assert as_trainer.post('/api/trainer-availability/', {'weekday': 1, 'start_time': '12:00', 'end_time': '06:00'}, format='json').status_code == 400
    assert as_trainer.post('/api/trainer-availability/', {'weekday': 9, 'start_time': '06:00', 'end_time': '12:00'}, format='json').status_code == 400
    assert as_client.post('/api/trainer-availability/', {'weekday': 0, 'start_time': '06:00', 'end_time': '12:00'}, format='json').status_code == 403
    assert len(as_client.get('/api/trainer-availability/').data) == 1  # sees own trainer's hours
    assert client_for(trainer2_user).get('/api/trainer-availability/').data == []


def test_feedback_flow(as_client, as_trainer, as_admin, trainer_user, client_user, trainer2_user):
    assert as_client.post('/api/feedback/', {'rating': 0}, format='json').status_code == 400
    assert as_client.post('/api/feedback/', {'rating': 6}, format='json').status_code == 400
    assert as_client.post('/api/feedback/', {'rating': 5, 'comment': 'Great sessions'}, format='json').status_code == 201
    assert as_client.post('/api/feedback/', {'rating': 1}, format='json').status_code == 400  # one a day
    assert as_trainer.post('/api/feedback/', {'rating': 5}, format='json').status_code == 403
    s = as_trainer.get('/api/feedback/summary/').data
    assert s['average'] == 5.0 and s['count'] == 1 and s['distribution']['5'] == 1
    assert client_for(trainer2_user).get('/api/feedback/').data['results'] == []
    assert Notification.objects.filter(user=trainer_user, title='New client feedback').exists()


def test_draft_gives_six_to_nine_exercises_per_day_without_repeats(as_trainer, client_user, gym):
    for level, goal in (('intermediate', 'muscle_building'), ('beginner', 'general_fitness'), ('advanced', 'strength'), ('beginner', 'weight_loss')):
        client_user.client_profile.experience_level = level; client_user.client_profile.goal = goal; client_user.client_profile.save()
        for days in (2, 4, 6):
            r = as_trainer.post('/api/workout-plans/generate-draft/', {'client': client_user.client_profile.pk, 'days_per_week': days}, format='json')
            assert r.status_code == 201, r.data
            for d in range(1, days + 1):
                ex = [i['exercise'] for i in r.data['items'] if i['day'] == d]
                assert 6 <= len(ex) <= 9, (level, goal, days, d, len(ex))
                assert len(ex) == len(set(ex)), 'a movement is repeated within one day'
                assert sorted(i['order'] for i in r.data['items'] if i['day'] == d) == list(range(1, len(ex) + 1))
