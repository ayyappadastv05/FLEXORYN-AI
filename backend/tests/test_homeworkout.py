"""Flexoryn Home: the rule engine, saving sessions, consent and privacy, and trainer assignments."""
import json
import os
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.homeworkout import engine
from apps.homeworkout.catalog import BY_SLUG
from apps.homeworkout.models import HomeAssignment, HomeExercise, HomeWorkoutSession
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db
FIXTURE = os.path.join(os.path.dirname(__file__), 'fixtures', 'home_workout_sequences.json')


def exid(api, slug):
    return next(e['id'] for e in api.get('/api/home-workout/exercises/').data if e['slug'] == slug)


def payload(api, slug='squat', reps=3, **kw):
    cfg = BY_SLUG[slug]['config']
    recs = engine.run(cfg, engine.synth_sequence(cfg, reps=reps, depth=cfg['good_below'] - 8 if 'good_below' in cfg and cfg.get('direction') != 'up' else None))
    body = {'exercise': exid(api, slug), 'source': 'camera', 'started_at': (timezone.now() - timedelta(minutes=5)).isoformat(), 'duration_seconds': 90, 'records': recs}
    body.update(kw)
    return body


def accept(api):
    assert api.post('/api/home-workout/consent/').status_code == 200


# ---- engine ----------------------------------------------------------------------------------------------------------------------------
def test_angle_geometry():
    assert engine.angle((1, 0), (0, 0), (0, 1)) == pytest.approx(90)
    assert engine.angle((1, 0), (0, 0), (-1, 0)) == pytest.approx(180)
    assert engine.angle((1, 0), (0, 0), (1, 0)) == pytest.approx(0)
    assert engine.angle((0, 0), (0, 0), (1, 1)) == 180      # a missing limb never crashes


def test_clean_squats_are_counted_without_flags():
    cfg = BY_SLUG['squat']['config']
    reps = engine.run(cfg, engine.synth_sequence(cfg, reps=5, depth=98))
    assert len(reps) == 5 and all(r['issues'] == [] for r in reps) and [r['index'] for r in reps] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize('kw,flag', [(dict(depth=114), 'shallow'), (dict(depth=98, rep_ms=600), 'too_fast'), (dict(depth=98, lean_deg=70), 'torso_lean'), (dict(depth=98, imbalance_deg=45), 'knee_balance')])
def test_each_squat_rule_flags_its_condition(kw, flag):
    cfg = BY_SLUG['squat']['config']
    reps = engine.run(cfg, engine.synth_sequence(cfg, reps=3, **kw))
    assert len(reps) == 3 and all(flag in r['issues'] for r in reps)


def test_pushup_body_line_and_lunge_lean_rules():
    pu, lg = BY_SLUG['push-up']['config'], BY_SLUG['lunge']['config']
    assert all('body_line' in r['issues'] for r in engine.run(pu, engine.synth_sequence(pu, reps=3, depth=88, line_dev_deg=35)))
    assert all(r['issues'] == [] for r in engine.run(pu, engine.synth_sequence(pu, reps=3, depth=88)))
    assert all('torso_lean' in r['issues'] for r in engine.run(lg, engine.synth_sequence(lg, reps=3, depth=100, lean_deg=40)))


def test_partial_movements_are_not_counted():
    cfg = BY_SLUG['squat']['config']
    assert engine.run(cfg, engine.synth_sequence(cfg, reps=4, depth=135)) == []      # never gets below the counting angle


def test_unseen_joints_are_ignored():
    cfg = BY_SLUG['squat']['config']
    rc = engine.RepCounter(cfg)
    lm = engine.synth_landmarks('knee', 170)
    lm[:, 2] = 0.1
    assert rc.update(0, lm) is None and rc.smoothed is None
    assert rc.update(1, []) is None and rc.smoothed is None


def test_python_engine_matches_recorded_fixture():
    data = json.load(open(FIXTURE))
    for case in data['cases']:
        frames = []
        for t, pts in case['frames']:
            arr = [[0.0, 0.0, 0.0]] * 33
            for i, v in pts.items():
                arr[int(i)] = v
            frames.append((t, arr))
        assert engine.run(data['configs'][case['exercise']], frames) == case['expected'], case['name']


def test_summary_feedback_is_rule_text_only():
    cfg = BY_SLUG['squat']['config']
    s = engine.summarise(cfg, [{'min_angle': 100, 'duration_ms': 2000, 'issues': []}, {'min_angle': 112, 'duration_ms': 800, 'issues': ['too_fast', 'shallow']}])
    assert s['clean_reps'] == 1 and s['best_min_angle'] == 100 and s['issue_counts'] == {'too_fast': 1, 'shallow': 1}
    assert 'Maintain a controlled movement.' in s['feedback']
    assert engine.summarise(cfg, [{'min_angle': 100, 'duration_ms': 2000, 'issues': []}])['feedback'][0].startswith('Good work')
    assert engine.summarise(cfg, [])['feedback'] == [] and engine.summarise(cfg, [])['avg_min_angle'] is None


def test_catalog_keeps_the_three_report_exercises_and_the_safety_note():
    assert {'squat', 'push-up', 'lunge'} <= set(BY_SLUG)
    assert set(BY_SLUG) == set(HomeExercise.objects.values_list('slug', flat=True))
    for e in BY_SLUG.values():
        assert any('pain' in t for t in e['tips']) and len(e['instructions']) >= 3


# ---- api: member ----------------------------------------------------------------------------------------------------------------------
def test_overview_starts_empty_and_needs_consent_for_camera(as_client):
    o = as_client.get('/api/home-workout/overview/').data
    assert o['settings']['camera_consent'] is False and o['settings']['share_with_trainer'] is True and o['stats']['sessions'] == 0
    assert 'not medical advice' in o['settings']['notice']
    r = as_client.post('/api/home-workout/sessions/', payload(as_client), format='json')
    assert r.status_code == 403 and 'camera notice' in r.data['detail']


def test_demo_sessions_need_no_camera_consent(as_client):
    r = as_client.post('/api/home-workout/sessions/', payload(as_client, source='demo'), format='json')
    assert r.status_code == 201 and r.data['source'] == 'demo'


def test_saving_a_session_stores_summary_and_analysis(as_client):
    accept(as_client)
    r = as_client.post('/api/home-workout/sessions/', payload(as_client, reps=4), format='json')
    assert r.status_code == 201
    d = r.data
    assert d['reps'] == 4 and len(d['records']) == 4 and d['analysis']['clean_reps'] == 4 and d['analysis']['feedback'][0].startswith('Good work')
    assert as_client.get(f"/api/home-workout/sessions/{d['id']}/").data['records'][0]['index'] == 1
    o = as_client.get('/api/home-workout/overview/').data
    assert o['stats']['sessions'] == 1 and o['stats']['total_reps'] == 4 and o['stats']['avg_clean_percent'] == 100 and o['recent'][0]['id'] == d['id']


def test_bad_session_data_is_rejected_cleanly(as_client):
    accept(as_client)
    base = payload(as_client)
    cases = [dict(records=[{'min_angle': 400, 'duration_ms': 1000, 'issues': []}]), dict(records=[{'min_angle': 90, 'duration_ms': 0}]),
             dict(records=[{'min_angle': 'x', 'duration_ms': 1000}]), dict(exercise=999999), dict(started_at=(timezone.now() + timedelta(days=1)).isoformat()),
             dict(started_at=(timezone.now() - timedelta(days=9)).isoformat()), dict(duration_seconds=99999), dict(source='robot'), dict(exercise='abc'),
             dict(records=[{'min_angle': 90, 'duration_ms': 1000, 'issues': ['x'] * 20}]), dict(assignment=424242)]
    for c in cases:
        r = as_client.post('/api/home-workout/sessions/', {**base, **c}, format='json')
        assert r.status_code in (400, 404), (c, r.status_code, r.data)
    assert HomeWorkoutSession.objects.count() == 0
    assert as_client.post('/api/home-workout/sessions/', {}, format='json').status_code == 400


def test_member_can_delete_but_never_read_someone_elses(as_client, other_client_user):
    from tests.conftest import client_for
    accept(as_client)
    sid = as_client.post('/api/home-workout/sessions/', payload(as_client), format='json').data['id']
    other = client_for(other_client_user)
    assert other.get(f'/api/home-workout/sessions/{sid}/').status_code == 404
    assert other.delete(f'/api/home-workout/sessions/{sid}/').status_code == 404
    assert as_client.delete(f'/api/home-workout/sessions/{sid}/').status_code == 204
    assert as_client.get(f'/api/home-workout/sessions/{sid}/').status_code == 404


def test_withdrawing_consent_blocks_camera_saving_again(as_client):
    accept(as_client)
    assert as_client.delete('/api/home-workout/consent/').data['camera_consent'] is False
    assert as_client.post('/api/home-workout/sessions/', payload(as_client), format='json').status_code == 403


# ---- privacy and roles ------------------------------------------------------------------------------------------------------------------
def test_admin_and_technician_have_no_access_at_all(as_admin, as_maint, as_client):
    accept(as_client)
    as_client.post('/api/home-workout/sessions/', payload(as_client), format='json')
    for api in (as_admin, as_maint):
        for url in ('overview/', 'sessions/', 'settings/', 'exercises/', 'assignments/', 'trainer/client/?client=1'):
            assert api.get('/api/home-workout/' + url).status_code == 403, url


def test_anonymous_is_rejected(anon):
    assert anon.get('/api/home-workout/overview/').status_code == 401


def test_trainer_sees_summaries_only_while_member_shares(as_client, as_trainer, client_user):
    accept(as_client)
    as_client.post('/api/home-workout/sessions/', payload(as_client), format='json')
    cid = client_user.client_profile.pk
    r = as_trainer.get(f'/api/home-workout/trainer/client/?client={cid}')
    assert r.status_code == 200 and r.data['shared'] is True and len(r.data['sessions']) == 1 and r.data['stats']['sessions'] == 1
    assert as_client.patch('/api/home-workout/settings/', {'share_with_trainer': False}, format='json').data['share_with_trainer'] is False
    r = as_trainer.get(f'/api/home-workout/trainer/client/?client={cid}')
    assert r.data['shared'] is False and r.data['sessions'] == [] and r.data['stats'] is None


def test_trainer_cannot_see_or_assign_to_a_client_that_is_not_theirs(as_trainer2, as_trainer, client_user):
    cid = client_user.client_profile.pk
    assert as_trainer2.get(f'/api/home-workout/trainer/client/?client={cid}').status_code == 403
    r = as_trainer2.post('/api/home-workout/assignments/', {'client': cid, 'exercise': exid(as_trainer, 'squat')}, format='json')
    assert r.status_code == 403
    for bad in ('abc', '0', '99999999999', ''):
        assert as_trainer.get(f'/api/home-workout/trainer/client/?client={bad}').status_code in (400, 404)


def test_member_cannot_use_trainer_endpoints(as_client, client_user):
    r = as_client.post('/api/home-workout/assignments/', {'client': client_user.client_profile.pk, 'exercise': exid(as_client, 'squat')}, format='json')
    assert r.status_code == 403
    assert as_client.get(f'/api/home-workout/trainer/client/?client={client_user.client_profile.pk}').status_code == 403


# ---- assignments -----------------------------------------------------------------------------------------------------------------------
def test_assignment_notifies_member_and_completes_with_enough_reps(as_client, as_trainer, client_user, trainer_user):
    accept(as_client)
    cid = client_user.client_profile.pk
    sq = exid(as_trainer, 'squat')
    r = as_trainer.post('/api/home-workout/assignments/', {'client': cid, 'exercise': sq, 'sets': 1, 'reps_per_set': 4, 'note': 'Slow'}, format='json')
    assert r.status_code == 201 and r.data['target_reps'] == 4
    assert Notification.objects.filter(user=client_user, link='/client/home-workout').count() == 1
    assert as_trainer.post('/api/home-workout/assignments/', {'client': cid, 'exercise': sq}, format='json').status_code == 409
    mine = as_client.get('/api/home-workout/assignments/').data
    assert len(mine) == 1 and mine[0]['exercise_slug'] == 'squat'
    aid = mine[0]['id']
    short = as_client.post('/api/home-workout/sessions/', payload(as_client, reps=2, assignment=aid), format='json')
    assert short.status_code == 201 and HomeAssignment.objects.get(pk=aid).is_active
    done = as_client.post('/api/home-workout/sessions/', payload(as_client, reps=4, assignment=aid), format='json')
    assert done.status_code == 201 and done.data['target_reps'] == 4
    a = HomeAssignment.objects.get(pk=aid)
    assert not a.is_active and a.completed_at
    assert Notification.objects.filter(user=trainer_user, title__contains='finished a home workout').count() == 1
    assert as_client.get('/api/home-workout/assignments/').data == []


def test_completion_alert_respects_sharing_choice(as_client, as_trainer, client_user, trainer_user):
    accept(as_client)
    as_client.patch('/api/home-workout/settings/', {'share_with_trainer': False}, format='json')
    as_trainer.post('/api/home-workout/assignments/', {'client': client_user.client_profile.pk, 'exercise': exid(as_trainer, 'squat'), 'sets': 1, 'reps_per_set': 2}, format='json')
    aid = as_client.get('/api/home-workout/assignments/').data[0]['id']
    assert as_client.post('/api/home-workout/sessions/', payload(as_client, reps=3, assignment=aid), format='json').status_code == 201
    assert not Notification.objects.filter(user=trainer_user, title__contains='finished a home workout').exists()


def test_assignment_must_match_exercise_and_belong_to_member(as_client, as_trainer, client_user, other_client_user, trainer2_user):
    from tests.conftest import client_for
    accept(as_client)
    as_trainer.post('/api/home-workout/assignments/', {'client': client_user.client_profile.pk, 'exercise': exid(as_trainer, 'squat')}, format='json')
    aid = as_client.get('/api/home-workout/assignments/').data[0]['id']
    wrong = payload(as_client, slug='lunge', assignment=aid)
    assert as_client.post('/api/home-workout/sessions/', wrong, format='json').status_code == 400
    other = client_for(other_client_user)
    accept(other)
    assert other.post('/api/home-workout/sessions/', payload(other, assignment=aid), format='json').status_code == 404


def test_trainer_can_cancel_only_own_assignment(as_client, as_trainer, as_trainer2, client_user):
    r = as_trainer.post('/api/home-workout/assignments/', {'client': client_user.client_profile.pk, 'exercise': exid(as_trainer, 'lunge')}, format='json')
    aid = r.data['id']
    assert as_trainer2.delete(f'/api/home-workout/assignments/{aid}/').status_code == 404
    assert as_trainer.delete(f'/api/home-workout/assignments/{aid}/').status_code == 204
    assert as_client.get('/api/home-workout/assignments/').data == []


def test_assignment_input_limits(as_trainer, client_user):
    cid, ex = client_user.client_profile.pk, exid(as_trainer, 'squat')
    for bad in ({'sets': 0}, {'sets': 11}, {'reps_per_set': 0}, {'reps_per_set': 51}, {'note': 'x' * 201}, {'due_on': 'tomorrow'}, {'exercise': 99999}):
        r = as_trainer.post('/api/home-workout/assignments/', {'client': cid, 'exercise': ex, **bad}, format='json')
        assert r.status_code in (400, 404), (bad, r.status_code)


def test_no_video_or_image_fields_exist_anywhere_in_the_data_model():
    from django.apps import apps
    for m in apps.get_app_config('homeworkout').get_models():
        for f in m._meta.get_fields():
            assert f.get_internal_type() not in ('ImageField', 'FileField', 'BinaryField'), (m.__name__, f.name)


# ---- focused 11-exercise library, red/green rules, hold mode, improve list -------------------------------------
from collections import Counter

from apps.homeworkout.catalog import CATALOG, PARTS

ALL = [e['slug'] for e in CATALOG]
METRICS = {'lean', 'balance', 'body_line', 'knee', 'hip', 'elbow', 'shoulder', 'elbow_balance', 'shoulder_tilt', 'hip_tilt'}


def test_home_library_has_exactly_11_distinct_exercises():
    counts = Counter(e['body_part'] for e in CATALOG)
    assert counts == {'legs': 2, 'chest': 1, 'back': 2, 'shoulders': 2, 'arms': 2, 'core': 2}
    assert len(CATALOG) == 11
    assert len(set(ALL)) == 11
    assert len({e['description'] for e in CATALOG}) == 11
    assert all(e['muscles'] and len(e['instructions']) >= 3 for e in CATALOG)


def test_catalog_sync_retires_removed_exercises_without_deleting_history(as_client):
    from apps.homeworkout.services import sync_catalog

    retired = HomeExercise.objects.create(slug='retired-home-exercise', name='Retired Home Exercise')
    sync_catalog()
    retired.refresh_from_db()
    assert retired.is_active is False
    assert HomeExercise.objects.filter(is_active=True).count() == 11
    assert HomeExercise.objects.filter(pk=retired.pk).exists()


@pytest.mark.parametrize('slug', ALL)
def test_every_exercise_config_is_consistent(slug):
    e = BY_SLUG[slug]
    cfg = e['config']
    assert e['body_part'] and e['muscles'] and e['instructions'] and cfg['start_hint'] and cfg['show'] and set(cfg['show']) <= METRICS | {cfg['joint']}
    assert cfg['joint'] in ('knee', 'hip', 'elbow', 'shoulder') and cfg['combine'] in ('mean', 'min', 'max') and cfg['equipment']
    for c in cfg['checks']:
        assert c['metric'] in METRICS and c['op'] in ('gt', 'lt') and c['message'] and c['tip'] and c['id'] in cfg['messages']
    if cfg.get('mode') == 'hold':
        h = cfg['hold']
        assert h['metric'] in METRICS and 0 <= h['min'] < h['max'] <= 180 and 3000 <= cfg['hold_ms'] <= 60000
    elif cfg['direction'] == 'up':
        assert 0 < cfg['top'] < cfg['count_above'] < cfg['good_above'] <= 180
    else:
        assert 0 < cfg['good_below'] < cfg['count_below'] < cfg['top'] <= 180


@pytest.mark.parametrize('slug', ALL)
def test_every_exercise_counts_clean_reps_and_flags_shallow_ones(slug):
    cfg = BY_SLUG[slug]['config']
    reps = engine.run(cfg, engine.synth_sequence(cfg, reps=3, rep_ms=max(2400, int(cfg.get('min_rep_ms', 0) * 1.7))))
    assert len(reps) == 3, reps
    assert all(0 <= r['min_angle'] <= 180 for r in reps)
    if cfg.get('mode') == 'hold':
        return
    clean = [r for r in reps if 'shallow' not in r['issues'] and 'too_fast' not in r['issues']]
    assert len(clean) == 3
    n = engine.normalised(cfg)
    just_enough = n['count_below'] - 4          # past the counting angle but not as far as the target
    depth = 180 - just_enough if n['flip'] else just_enough
    shallow = engine.run(cfg, engine.synth_sequence(cfg, reps=3, depth=depth, rep_ms=max(2400, cfg['min_rep_ms'] + 1200)))
    assert shallow and all('shallow' in r['issues'] for r in shallow)


@pytest.mark.parametrize('slug', [s for s in ALL if BY_SLUG[s]['config'].get('mode') != 'hold' and BY_SLUG[s]['config']['min_rep_ms'] >= 700])
def test_a_rushed_repetition_is_flagged_too_fast(slug):
    cfg = BY_SLUG[slug]['config']
    reps = engine.run(cfg, engine.synth_sequence(cfg, reps=3, fps=30, rep_ms=max(300, int(cfg['min_rep_ms'] * 0.6))))
    assert reps and all('too_fast' in r['issues'] for r in reps)


def test_up_direction_counts_an_opening_joint_and_reports_the_real_angle():
    cfg = BY_SLUG['lateral-raise']['config']
    reps = engine.run(cfg, engine.synth_sequence(cfg, reps=4, depth=92))
    assert len(reps) == 4 and all(r['min_angle'] > 85 for r in reps)         # the highest angle reached, not a mirrored number
    assert engine.run(cfg, engine.synth_sequence(cfg, reps=4, depth=70)) == []   # never raised high enough


def test_hold_exercise_counts_a_hold_only_when_the_time_is_reached():
    cfg = BY_SLUG['plank']['config']
    assert len(engine.run(cfg, engine.synth_sequence(cfg, reps=2))) == 2
    short = dict(cfg, hold_ms=cfg['hold_ms'] * 4)       # the same frames, but a hold four times as long was asked for
    assert engine.run(short, engine.synth_sequence(cfg, reps=2)) == []
    sag = engine.run(cfg, engine.synth_sequence(cfg, reps=1, depth=152))   # in the position band, but hips sagging
    assert sag and 'body_line_lt' in sag[0]['issues']


def test_a_broken_check_is_flagged_by_name():
    cfg = BY_SLUG['bicep-curl']['config']
    lm = engine.synth_landmarks('shoulder', 70)         # upper arm raised well away from the body
    assert engine.body_metrics(lm)['shoulder'] > 40
    assert engine.body_metrics(engine.synth_landmarks('shoulder', 20))['shoulder'] < 40
    wide = BY_SLUG['lateral-raise']['config']
    assert {c['id'] for c in wide['checks']} == {'elbow_lt', 'lean_gt'}


def test_improve_lists_the_most_frequent_conditions_with_fixed_tips():
    cfg = BY_SLUG['squat']['config']
    recs = [{'index': i, 'min_angle': 110.0, 'duration_ms': 900, 'issues': ['too_fast', 'shallow'] if i < 3 else ['too_fast']} for i in range(1, 5)]
    counts = engine.summarise(cfg, recs)['issue_counts']
    out = engine.improve(cfg, counts, recs)
    assert [o['id'] for o in out] == ['too_fast', 'shallow'] and out[0]['count'] == 4 and out[0]['reps'] == [1, 2, 3, 4] and out[1]['reps'] == [1, 2]
    assert out[0]['tip'] == engine.FIX_FAST and all(o['tip'] and o['message'] for o in out)
    assert engine.improve(cfg, {}, []) == []


def test_exercises_api_exposes_body_part_and_improve(as_client):
    data = as_client.get('/api/home-workout/exercises/').data
    assert len(data) == len(CATALOG) and {e['body_part'] for e in data} == {k for k, _ in PARTS}
    accept(as_client)
    sid = as_client.post('/api/home-workout/sessions/', payload(as_client, 'lateral-raise', reps=2), format='json').data['id']
    detail = as_client.get(f'/api/home-workout/sessions/{sid}/').data
    assert detail['exercise_slug'] == 'lateral-raise' and isinstance(detail['analysis']['improve'], list)
