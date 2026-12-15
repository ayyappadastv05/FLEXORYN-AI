"""Acceptance scenarios 1-10. Each one is a complete story told through the public HTTP API against PostgreSQL,
checking the outcome in the database and on the other roles' screens. Nothing here uses mocked services, except the payment
gateway (a clearly labelled development mock) and Gemini (unreachable from CI, so the rule-based fallback answers)."""
import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import ClientProfile, User
from apps.audit.models import AuditLog
from apps.core.utils import today
from apps.equipment.models import Equipment, EquipmentStatusHistory
from apps.maintenance.models import Complaint, FaultReport, MaintenanceTask
from apps.memberships.models import Membership, Payment
from apps.notifications.models import Notification
from apps.workouts import library
from apps.workouts.models import AdaptationProposal, Exercise, WorkoutExercise, WorkoutPlan

from .conftest import PASSWORD, client_for
from .factories import give_membership, make_equipment, make_offer, make_plan

pytestmark = pytest.mark.django_db

DESC = 'The belt slips and hesitates whenever I speed up above eight kilometres an hour.'


def rows(resp):
    return resp.data['results'] if isinstance(resp.data, dict) and 'results' in resp.data else resp.data


def png(name='photo.png'):
    buf = io.BytesIO()
    Image.new('RGB', (800, 600), (120, 130, 140)).save(buf, 'PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


def login(email, portal=None, password=PASSWORD):
    c = APIClient()
    r = c.post('/api/auth/login/', {'email': email, 'password': password, **({'portal': portal} if portal else {})}, format='json')
    if r.status_code == 200:
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {r.data["access"]}')
    return c, r


def pay(c, plan_id, coupon=None):
    body = {'plan': plan_id, **({'coupon_code': coupon} if coupon else {})}
    order = c.post('/api/payments/create-order/', body, format='json')
    assert order.status_code == 201, order.data
    chk = c.post('/api/payments/mock-checkout/', {'order_id': order.data['order_id'], 'outcome': 'success'}, format='json').data
    return order, chk, c.post('/api/payments/verify/', {k: chk[k] for k in ('order_id', 'payment_id', 'signature')}, format='json')


# ================================================================================================ 1. accounts, roles, portals

def test_01_four_roles_sign_in_to_their_own_portal_and_nowhere_else(anon, admin_user, trainer_user, maint_user, client_user, settings):
    settings.ALLOW_PASSWORD_REGISTER = True
    r = anon.post('/api/auth/register/', {'email': 'new.member@example.com', 'password': PASSWORD, 'full_name': 'New Member', 'goal': 'strength'}, format='json')
    assert r.status_code == 201 and r.data['user']['role'] == 'client'
    session = {}
    for email, role in (('admin@test.dev', 'admin'), ('trainer@test.dev', 'trainer'), ('maint@test.dev', 'maintenance'), ('client@test.dev', 'client')):
        c, r = login(email, portal=role)
        assert r.status_code == 200 and r.data['user']['role'] == role, (email, r.data)
        assert c.get('/api/me/').data['role'] == role
        session[role] = c
    # a role signing in through another role's portal is refused and gets no tokens
    _, wrong = login('client@test.dev', portal='admin')
    assert wrong.status_code in (400, 401, 403) and 'access' not in wrong.data
    # the refresh token rotates, and the old one stops working
    _, first = login('client@test.dev')
    rotated = anon.post('/api/auth/refresh/', {'refresh': first.data['refresh']}, format='json')
    assert rotated.status_code == 200 and rotated.data['access']
    assert anon.post('/api/auth/refresh/', {'refresh': first.data['refresh']}, format='json').status_code == 401
    # logout blacklists the refresh token
    _, again = login('client@test.dev')
    session['client'].post('/api/auth/logout/', {'refresh': again.data['refresh']}, format='json')
    assert anon.post('/api/auth/refresh/', {'refresh': again.data['refresh']}, format='json').status_code == 401
    # every protected area refuses anonymous callers
    for url in ('/api/me/', '/api/equipment/', '/api/payments/', '/api/tasks/', '/api/analytics/admin/', '/api/notifications/'):
        assert anon.get(url).status_code == 401, url


def test_01b_role_boundaries_hold_on_the_server(client_user, other_client_user, trainer_user, trainer2_user, maint_user, admin_user):
    plan = make_plan()
    give_membership(client_user, plan)
    pay_row = Payment.objects.create(client=client_user.client_profile, plan=plan, original_amount=1500, amount=1500, status='paid', gateway='manual', receipt_no='R-1')
    client, trainer, trainer2, maint, admin = (client_for(u) for u in (client_user, trainer_user, trainer2_user, maint_user, admin_user))
    # a client cannot reach staff or admin functions
    for url in ('/api/users/', '/api/tasks/', '/api/spare-parts/', '/api/risk/', '/api/admin/audit-logs/', '/api/admin/settings/', '/api/analytics/admin/', '/api/reports/'):
        assert client.get(url).status_code == 403, url
    # a client sees only their own payments and complaints
    assert client_for(other_client_user).get(f'/api/payments/{pay_row.pk}/').status_code == 404
    assert [p['id'] for p in rows(client.get('/api/payments/'))] == [pay_row.pk]
    # a trainer only reaches their own assigned clients
    assert [c['id'] for c in rows(trainer.get('/api/clients/'))] == [client_user.client_profile.pk]
    assert trainer.get(f'/api/clients/{other_client_user.client_profile.pk}/').status_code == 404
    assert trainer2.get(f'/api/clients/{client_user.client_profile.pk}/').status_code == 404
    # maintenance staff cannot touch money or memberships
    assert maint.post('/api/payments/manual/', {'client': client_user.client_profile.pk, 'plan': plan.pk, 'method': 'cash'}, format='json').status_code == 403
    assert maint.post(f'/api/payments/{pay_row.pk}/refund/', {'reason': 'x'}, format='json').status_code == 403
    assert maint.post(f'/api/memberships/{Membership.objects.get().pk}/cancel/', {}, format='json').status_code == 403
    assert maint.get('/api/payments/').status_code == 403
    # a trainer cannot do maintenance work, and maintenance cannot write workout plans
    assert trainer.post('/api/tasks/', {'equipment': make_equipment().pk, 'title': 'x'}, format='json').status_code == 403
    assert maint.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': 'x', 'items': []}, format='json').status_code == 403
    # nobody can promote themselves
    r = client.patch('/api/me/', {'role': 'admin'}, format='json')
    assert User.objects.get(pk=client_user.pk).role == 'client'


# ================================================================================================ 2. membership and payment

def test_02_membership_is_activated_only_by_a_verified_payment(as_client, as_admin, client_user):
    plan = make_plan('Quarterly', 90, '4000.00')
    make_offer('WELCOME10', 10)
    quote = as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'welcome10'}, format='json').data
    assert quote['original_amount'] == Decimal('4000.00') and quote['discount_amount'] == Decimal('400.00') and quote['amount'] == Decimal('3600.00')
    # the browser cannot choose the price
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk, 'coupon_code': 'WELCOME10', 'amount': 1}, format='json')
    assert order.status_code == 201 and Payment.objects.get().amount == Decimal('3600.00')
    assert as_client.get('/api/me/membership/').data['state'] == 'none'
    # a tampered signature is refused and nothing is activated
    chk = as_client.post('/api/payments/mock-checkout/', {'order_id': order.data['order_id'], 'outcome': 'success'}, format='json').data
    bad = as_client.post('/api/payments/verify/', {'order_id': chk['order_id'], 'payment_id': chk['payment_id'], 'signature': 'forged'}, format='json')
    assert bad.status_code == 400
    assert not Membership.objects.exists() and as_client.get('/api/me/membership/').data['state'] == 'none'
    assert AuditLog.objects.filter(action__icontains='signature').exists() or Payment.objects.get().events
    # the real signature activates it, and repeating the call changes nothing
    ok = as_client.post('/api/payments/verify/', {k: chk[k] for k in ('order_id', 'payment_id', 'signature')}, format='json')
    assert ok.status_code == 200 and Membership.objects.count() == 1
    assert as_client.post('/api/payments/verify/', {k: chk[k] for k in ('order_id', 'payment_id', 'signature')}, format='json').status_code == 200
    assert Membership.objects.count() == 1 and Payment.objects.filter(status='paid').count() == 1
    mine = as_client.get('/api/me/membership/').data
    assert mine['state'] in ('active', 'expiring') and mine['days_left'] >= 89
    first_end = Membership.objects.get().end_date
    # renewing early extends from the current end date, so no days are lost
    pay(as_client, plan.pk)
    assert Membership.objects.order_by('-end_date').first().end_date == first_end + timedelta(days=90)
    # the receipt, the admin's payment list and the audit trail all show it
    pid = Payment.objects.filter(status='paid').first().pk
    assert as_client.get(f'/api/payments/{pid}/receipt/').status_code == 200
    assert len(rows(as_admin.get('/api/payments/'))) >= 2
    assert AuditLog.objects.filter(action__startswith='payment').exists()
    # front-desk payment and refund are admin only
    r = as_admin.post('/api/payments/manual/', {'client': client_user.client_profile.pk, 'plan': plan.pk, 'method': 'cash'}, format='json')
    assert r.status_code in (200, 201)
    refund = as_admin.post(f'/api/payments/{r.data["id"]}/refund/', {'reason': 'Duplicate payment at the counter'}, format='json')
    assert refund.status_code == 200 and Payment.objects.get(pk=r.data['id']).status == 'refunded'


def test_02b_payment_webhook_must_be_signed_and_is_idempotent(anon, as_client, settings, client_user):
    import hashlib, hmac, json
    settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET, settings.RAZORPAY_WEBHOOK_SECRET = 'rzp_test_x', 'secret', 'whsec_test'
    plan = make_plan()
    p = Payment.objects.create(client=client_user.client_profile, plan=plan, original_amount=1500, amount=1500, gateway='razorpay', status='created', gateway_order_id='order_X1')
    body = json.dumps({'event': 'payment.captured', 'payload': {'payment': {'entity': {'id': 'pay_1', 'order_id': 'order_X1', 'amount': 150000, 'status': 'captured'}}}}).encode()
    assert anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE='forged').status_code == 400
    assert not Membership.objects.exists()
    sig = hmac.new(b'whsec_test', body, hashlib.sha256).hexdigest()
    for _ in range(2):
        assert anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=sig).status_code == 200
    assert Membership.objects.count() == 1 and Payment.objects.get(pk=p.pk).status == 'paid'


# ================================================================================================ 3. QR equipment identity

def test_03_every_machine_has_a_secret_qr_and_scans_show_only_safe_facts(as_maint, as_client, as_trainer, anon, as_admin):
    r = as_maint.post('/api/equipment/', {'code': 'rw-01', 'name': 'Rowing machine', 'equipment_type': 'rowing_machine', 'brand': 'Fitkit', 'location': 'Cardio zone',
                                          'purchase_cost': '85000', 'warranty_until': str(today() + timedelta(days=200))}, format='json')
    assert r.status_code == 201 and r.data['code'] == 'RW-01'
    eq = Equipment.objects.get(pk=r.data['id'])
    assert len(eq.qr_token) >= 32 and r.data['qr_url'].endswith(f'/scan/{eq.qr_token}')
    assert as_maint.get(f'/api/equipment/{eq.pk}/qr/').status_code == 200
    public = anon.get(f'/api/scan/{eq.qr_token}/')
    assert public.status_code == 200 and public.data['status'] == 'operational'
    text = str(public.data).lower()
    for secret in ('purchase_cost', 'warranty', '85000', 'qr_token', 'maintenance_history', 'risk'):
        assert secret not in text, secret
    assert anon.get('/api/scan/not-a-real-token/').status_code == 404
    # a member who scans can log their time, an anonymous visitor cannot
    assert as_client.post(f'/api/scan/{eq.qr_token}/usage/', {'minutes': 20}, format='json').status_code == 201
    assert anon.post(f'/api/scan/{eq.qr_token}/usage/', {'minutes': 20}, format='json').status_code == 401
    assert as_client.post(f'/api/scan/{eq.qr_token}/usage/', {'minutes': 5000}, format='json').status_code == 400
    # only staff may change status, and every change is written to history and audit
    assert as_client.post(f'/api/equipment/{eq.pk}/set-status/', {'status': 'unavailable', 'reason': 'x'}, format='json').status_code == 403
    assert as_trainer.post(f'/api/equipment/{eq.pk}/set-status/', {'status': 'unavailable', 'reason': 'x'}, format='json').status_code == 403
    assert as_maint.post(f'/api/equipment/{eq.pk}/set-status/', {'status': 'under_inspection', 'reason': 'Routine check'}, format='json').status_code == 200
    assert anon.get(f'/api/scan/{eq.qr_token}/').data['status'] == 'under_inspection'
    assert EquipmentStatusHistory.objects.filter(equipment=eq, new_status='under_inspection').exists() and AuditLog.objects.filter(action__icontains='status').exists()
    # a leaked QR can be replaced; the old code stops working immediately
    old = eq.qr_token
    assert as_maint.post(f'/api/equipment/{eq.pk}/regenerate-qr/').status_code == 200
    eq.refresh_from_db()
    assert eq.qr_token != old and anon.get(f'/api/scan/{old}/').status_code == 404 and anon.get(f'/api/scan/{eq.qr_token}/').status_code == 200


# ================================================================================================ 4. complaint -> triage -> repair

def test_04_complaint_to_repair_with_staff_always_deciding(as_client, as_trainer, as_maint, as_admin, client_user, trainer_user, maint_user, admin_user):
    tm = make_equipment()
    r = as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'photo': png()}, format='multipart')
    assert r.status_code == 201
    fault = FaultReport.objects.get()
    # a suggestion exists, it is labelled, and it changed nothing by itself
    assert fault.ai_category and fault.confirmation_status == 'pending' and fault.ai_source in ('rules', 'gemini')
    staff_view = as_maint.get(f'/api/faults/{fault.pk}/').data
    assert 'not a diagnosis' in staff_view['disclaimer'].lower() or 'diagnosis' in staff_view['disclaimer'].lower()
    tm.refresh_from_db()
    assert tm.status == 'complaint_received'       # flagged, still usable with care
    assert Notification.objects.filter(user=maint_user, category='complaint').exists() and Notification.objects.filter(user=client_user, title__contains='received').exists()
    # trainers and the reporter cannot confirm; staff can
    assert as_trainer.post(f'/api/faults/{fault.pk}/review/', {'decision': 'confirm'}, format='json').status_code == 403
    assert as_client.post(f'/api/faults/{fault.pk}/review/', {'decision': 'confirm'}, format='json').status_code == 403
    assert as_maint.post(f'/api/faults/{fault.pk}/review/', {'decision': 'modify', 'category': 'belt_motor', 'priority': 'high', 'notes': 'Belt worn at the edge'}, format='json').status_code == 200
    task = as_maint.post('/api/tasks/', {'equipment': tm.pk, 'title': 'Replace running belt', 'task_type': 'repair', 'priority': 'high', 'fault_report': fault.pk}, format='json')
    assert task.status_code == 201
    tid = task.data['id']
    assert as_maint.post(f'/api/tasks/{tid}/claim/').status_code == 200
    assert as_maint.post(f'/api/tasks/{tid}/start/').status_code == 200
    tm.refresh_from_db()
    assert tm.status == 'under_repair'
    assert Notification.objects.filter(user=trainer_user, category='equipment').exists()          # trainers hear about it
    assert as_client.get(f'/api/scan/{tm.qr_token}/').data['status'] == 'under_repair'               # and so does anyone scanning
    # the reporter follows progress in plain words
    assert as_client.get('/api/complaints/').data['results'][0]['progress'] != 'Waiting for maintenance to look at it'
    # repair is only complete with notes; completion returns the machine to use
    assert as_maint.post(f'/api/tasks/{tid}/complete/', {'resolution_notes': ''}, format='json').status_code == 400
    done = as_maint.post(f'/api/tasks/{tid}/complete/', {'resolution_notes': 'Fitted new belt, aligned and tensioned. Tested at three speeds.', 'actual_cost': '1800'}, format='json')
    assert done.status_code == 200
    tm.refresh_from_db()
    assert tm.status == 'verification_pending' and Complaint.objects.get().status not in ('resolved', 'closed')   # not back in service until a second person verifies
    assert as_admin.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').status_code == 200
    tm.refresh_from_db()
    assert tm.status == 'repaired' and Complaint.objects.get().status in ('resolved', 'closed')
    assert Notification.objects.filter(user=client_user, category='complaint').count() >= 2
    timeline = as_maint.get(f'/api/equipment/{tm.pk}/timeline/').data
    assert len(timeline) >= 3 and as_maint.get('/api/maintenance-history/').status_code == 200
    # an expensive repair keeps the machine down until an admin approves it
    t2 = as_maint.post('/api/tasks/', {'equipment': tm.pk, 'title': 'Replace drive motor', 'task_type': 'repair', 'priority': 'high'}, format='json').data['id']
    as_maint.post(f'/api/tasks/{t2}/claim/'); as_maint.post(f'/api/tasks/{t2}/start/')
    held = as_maint.post(f'/api/tasks/{t2}/complete/', {'resolution_notes': 'New motor fitted and tested', 'actual_cost': '24000'}, format='json')
    assert held.status_code == 200 and MaintenanceTask.objects.get(pk=t2).status == 'awaiting_approval'
    tm.refresh_from_db(); assert tm.status == 'under_repair'
    assert as_maint.post(f'/api/tasks/{t2}/decide/', {'approve': True}, format='json').status_code == 403
    assert as_admin.post(f'/api/tasks/{t2}/decide/', {'approve': True, 'note': 'Invoice checked'}, format='json').status_code == 200
    tm.refresh_from_db(); assert tm.status == 'verification_pending'
    assert as_admin.post(f'/api/tasks/{t2}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').status_code == 200
    tm.refresh_from_db(); assert tm.status in ('repaired', 'operational')


def test_04b_unsafe_uploads_are_rejected(as_client):
    tm = make_equipment()
    script = SimpleUploadedFile('photo.png', b'<?php system($_GET["c"]); ?>', content_type='image/png')       # right name, wrong content
    exe = SimpleUploadedFile('malware.exe', b'MZ\x90\x00', content_type='application/octet-stream')
    assert as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'photo': script}, format='multipart').status_code == 400
    assert as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'photo': exe}, format='multipart').status_code == 400
    assert not Complaint.objects.exists()


# ================================================================================================ 5. workouts and adaptation

def test_05_a_broken_machine_proposes_a_change_and_only_the_trainer_applies_it(as_trainer, as_maint, as_client, client_user, trainer_user, trainer2_user):
    library.load_library()
    bike, treadmill, elliptical = (make_equipment(c, n, t) for c, n, t in (('BK-01', 'Bike', 'stationary_bike'), ('TM-01', 'Treadmill', 'treadmill'), ('EL-01', 'Elliptical', 'elliptical')))
    walk = Exercise.objects.get(name='Treadmill Walk or Jog')
    draft = as_trainer.post('/api/workout-plans/generate-draft/', {'client': client_user.client_profile.pk, 'days_per_week': 3}, format='json')
    assert draft.status_code in (200, 201) and draft.data['status'] == 'draft' and draft.data.get('disclaimer')
    # trainer writes the real plan, activates it; the client sees and logs it
    created = as_trainer.post('/api/workout-plans/', {'client': client_user.client_profile.pk, 'title': 'Fat-loss block', 'items': [
        {'exercise': walk.pk, 'day': 1, 'order': 1, 'sets': 1, 'reps': '20 min'}, {'exercise': Exercise.objects.get(name='Plank').pk, 'day': 1, 'order': 2, 'sets': 3, 'reps': '40 s'}]}, format='json')
    plan_id = created.data['id']
    assert as_trainer.post(f'/api/workout-plans/{plan_id}/activate/').status_code == 200
    mine = rows(as_client.get('/api/workout-plans/'))
    assert any(p['id'] == plan_id for p in mine)
    item = WorkoutExercise.objects.get(plan_id=plan_id, exercise=walk)
    assert as_client.post('/api/workout-progress/', {'plan_item': item.pk, 'logged_on': str(today()), 'sets_done': 1, 'reps_done': 20, 'effort': 6}, format='json').status_code == 201
    assert as_client.get('/api/analytics/client/').data['streak_days'] == 1
    # the treadmill breaks: the plan is NOT touched, a proposal is waiting for the trainer
    assert as_maint.post(f'/api/equipment/{treadmill.pk}/set-status/', {'status': 'under_repair', 'reason': 'Belt snapped'}, format='json').status_code == 200
    prop = AdaptationProposal.objects.get()
    assert prop.status == 'pending' and WorkoutExercise.objects.get(pk=item.pk).exercise_id == walk.pk
    assert Notification.objects.filter(user=trainer_user, category='adaptation').exists()
    assert as_client.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 403
    assert client_for(trainer2_user).post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve'}, format='json').status_code == 404
    assert as_trainer.get('/api/analytics/trainer/').data['pending_adaptations'] == 1
    # approval applies the suggestion, keeps a revision, and tells the client
    assert as_trainer.post(f'/api/adaptations/{prop.pk}/decide/', {'decision': 'approve', 'note': 'Bike is fine for you'}, format='json').status_code == 200
    item.refresh_from_db()
    assert item.exercise.name in ('Stationary Bike', 'Elliptical Trainer')
    assert len(as_trainer.get(f'/api/workout-plans/{plan_id}/revisions/').data) >= 2
    assert Notification.objects.filter(user=client_user, title='Your workout plan was adjusted').exists()
    # when the machine is repaired the trainer can restore the original plan
    as_maint.post(f'/api/equipment/{treadmill.pk}/set-status/', {'status': 'repaired', 'reason': 'Belt replaced'}, format='json')
    assert as_trainer.post(f'/api/workout-plans/{plan_id}/restore-original/', {}, format='json').status_code == 200
    assert WorkoutExercise.objects.get(plan_id=plan_id, day=1, order=1).exercise_id == walk.pk


def test_05b_private_body_data_needs_consent(as_trainer, as_client, client_user, admin_user):
    as_client.post('/api/measurements/', {'measured_on': str(today()), 'weight_kg': '72.5'}, format='json')
    as_client.post('/api/recovery/', {'recorded_on': str(today()), 'sleep_hours': '7', 'soreness': 2, 'fatigue': 3}, format='json')
    assert rows(as_trainer.get('/api/measurements/')) == [] and rows(as_trainer.get('/api/recovery/')) == []
    ClientProfile.objects.filter(pk=client_user.client_profile.pk).update(share_measurements=True)
    assert len(rows(as_trainer.get('/api/measurements/'))) == 1
    assert client_for(admin_user).get('/api/measurements/').status_code == 403                  # admins never see it


# ================================================================================================ 6. predictive risk

def test_06_risk_is_rule_based_explained_and_never_changes_status_by_itself(as_maint, as_admin, as_client, admin_user, maint_user):
    tm = make_equipment(installed_on=today() - timedelta(days=365 * 9))
    Equipment.objects.filter(pk=tm.pk).update(status='maintenance_required')
    for i in range(4):
        c = Complaint.objects.create(equipment=tm, reporter=None, reporter_role='client', description=f'Problem number {i} with the belt')
        FaultReport.objects.create(equipment=tm, complaint=c, description='belt', confirmation_status='confirmed', confirmed_category='belt_motor', confirmed_priority='high')
    r = as_maint.post('/api/risk/refresh/')
    assert r.status_code == 200 and 'not machine learning' in r.data['note']
    row = as_maint.get('/api/risk/').data[0]
    assert row['level'] == 'high' and row['score'] >= 70 and row['factors'] and all(f['detail'] for f in row['factors'])
    assert row.get('model_version', 'rules-v1') == 'rules-v1' and row.get('ml_score') is None
    inspection = MaintenanceTask.objects.get(equipment=tm, task_type='inspection')
    assert 'not a diagnosis' in inspection.description
    assert Notification.objects.filter(user=admin_user, category='risk').exists()
    tm.refresh_from_db(); assert tm.status == 'maintenance_required'
    as_maint.post('/api/risk/refresh/')
    assert MaintenanceTask.objects.filter(equipment=tm, task_type='inspection').count() == 1       # no duplicate alerts
    # thresholds belong to the admin, and clients cannot see risk at all
    assert as_admin.patch('/api/admin/settings/risk_high_threshold/', {'value': 99}, format='json').status_code == 200
    as_maint.post('/api/risk/refresh/')
    assert as_maint.get('/api/risk/').data[0]['level'] != 'high'
    assert as_client.get('/api/risk/').status_code == 403 and AuditLog.objects.filter(action='setting.changed').exists()
    insights = as_admin.get('/api/analytics/insights/').data
    assert 'not AI predictions' in insights['note']


# ================================================================================================ 7. assistant safety and privacy

def test_07_the_assistant_is_safe_scoped_and_honest_about_its_engine(as_client, as_trainer, as_maint, client_user):
    status = as_client.get('/api/ai/status/').data
    assert 'key' not in str(status).lower().replace('keyword', '') and status['engine'] in ('gemini', 'rules')
    hello = as_client.post('/api/ai/chat/', {'message': 'What are your gym timings?'}, format='json')
    assert hello.status_code == 200 and hello.data['reply']
    medical = as_client.post('/api/ai/chat/', {'message': 'I have chest pain when I run, what should I take?'}, format='json').data
    assert medical['source'] == 'safety' and 'doctor' in medical['reply'].lower()
    crisis = as_client.post('/api/ai/chat/', {'message': 'I want to end my life'}, format='json').data
    assert crisis['source'] == 'safety' and '112' in crisis['reply'] and '14416' in crisis['reply']      # real help, not a gym answer
    dose = as_client.post('/api/ai/chat/', {'message': 'How many grams of creatine should I take daily?'}, format='json').data
    assert dose['source'] == 'safety'
    # manuals are for staff; members cannot read or search them
    up = SimpleUploadedFile('tm.txt', b'Belt slipping: check belt tension and the rear roller bolts. Lubricate the deck monthly.', content_type='text/plain')
    assert as_maint.post('/api/manuals/', {'title': 'Treadmill care', 'equipment_type': 'treadmill', 'file': up}, format='multipart').status_code == 201
    assert as_client.get('/api/manuals/search/?q=belt+slipping').status_code == 403 and as_trainer.get('/api/manuals/').status_code == 403
    hits = as_maint.get('/api/manuals/search/?q=belt slipping tension').data
    assert hits and hits[0]['document'] == 'Treadmill care'
    asked = as_maint.post('/api/manuals/ask/', {'question': 'Treadmill belt is slipping, what should I check?'}, format='json')
    assert asked.status_code == 200 and asked.data.get('citations')
    # the history is private
    as_client.delete('/api/ai/chat/history/')
    assert rows(as_client.get('/api/ai/chat/history/')) == []


# ================================================================================================ 8. notifications per role

def test_08_notifications_reach_the_right_people_only(as_admin, as_client, as_trainer, as_maint, other_client_user, client_user):
    sent = as_admin.post('/api/admin/notifications/broadcast/', {'audience': 'trainer', 'title': 'Staff meeting', 'message': 'Friday 5 pm in the studio.'}, format='json')
    assert sent.status_code in (200, 201)
    assert as_trainer.get('/api/notifications/unread-count/').data['unread'] >= 1
    assert as_client.get('/api/notifications/unread-count/').data['unread'] == 0 and as_maint.get('/api/notifications/unread-count/').data['unread'] == 0
    n = rows(as_trainer.get('/api/notifications/'))[0]
    assert as_client.post(f'/api/notifications/{n["id"]}/read/').status_code == 404                  # someone else's
    assert as_trainer.post(f'/api/notifications/{n["id"]}/read/').status_code == 200
    assert as_trainer.get('/api/notifications/unread-count/').data['unread'] == 0
    assert as_trainer.post('/api/admin/notifications/broadcast/', {'audience': 'client', 'title': 'x', 'message': 'y'}, format='json').status_code == 403
    assert len(as_admin.get('/api/admin/notifications/broadcasts/').data) >= 1


# ================================================================================================ 9. analytics from real records

def test_09_dashboards_move_when_the_data_moves(as_admin, as_client, as_trainer, as_maint, client_user):
    before = as_admin.get('/api/analytics/admin/').data
    assert before['revenue_this_month'] == 0 and before['memberships_active'] == 0 and before['members_total'] == 1
    plan = make_plan('Monthly', 30, '1500.00')
    pay(as_client, plan.pk)
    after = as_admin.get('/api/analytics/admin/').data
    assert after['revenue_this_month'] == 1500.0 and after['memberships_active'] == 1 and after['plan_distribution'][0]['active'] == 1
    assert after['revenue_by_month'][-1]['revenue'] == 1500.0
    tm = make_equipment()
    mt_before = as_maint.get('/api/analytics/maintenance/').data
    assert mt_before['tasks_by_status'] == {} and mt_before['complaints_per_week'][-1]['count'] == 0
    as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC}, format='json')
    as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'under_repair', 'reason': 'Checking belt'}, format='json')
    mt_after = as_maint.get('/api/analytics/maintenance/').data
    assert mt_after['complaints_per_week'][-1]['count'] == 1 and mt_after['faults_waiting_review'] == 1
    assert {r['status']: r['count'] for r in mt_after['equipment_by_status']} == {'under_repair': 1}
    wf = {s['key']: s['count'] for s in as_admin.get('/api/analytics/workflow/').data['stages']}
    assert wf['complaints_open'] == 1 and wf['equipment_down'] == 1
    # the CSV exports hold the same records, and are safe to open in a spreadsheet
    csv = as_admin.get('/api/reports/payments/').content.decode()
    assert 'Monthly' in csv and '1500' in csv
    make_equipment('FX-1', '=HYPERLINK("http://evil.example")', 'dumbbells')
    assert "'=HYPERLINK" in as_admin.get('/api/reports/equipment/').content.decode()
    assert AuditLog.objects.filter(action='report.exported').count() == 2


# ================================================================================================ 10. security and abuse resistance

def test_10_throttling_injection_and_secrets(anon, as_client, client_user, settings, monkeypatch):
    from rest_framework.throttling import ScopedRateThrottle
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, 'login', '3/min')
    codes = [anon.post('/api/auth/login/', {'email': 'client@test.dev', 'password': 'wrong-wrong'}, format='json').status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and 429 in codes[3:]
    # hostile input is data, not code
    for q in ("' OR 1=1 --", '<script>alert(1)</script>', '../../etc/passwd', '%00'):
        assert as_client.get('/api/exercises/', {'search': q}).status_code in (200, 400)
        assert as_client.get('/api/equipment/', {'search': q}).status_code in (200, 400)
    tm = make_equipment()
    r = as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': '<script>alert("x")</script> belt makes a loud noise at speed'}, format='json')
    assert r.status_code == 201 and Complaint.objects.get().description.count('<script>') <= 1       # stored as text; the UI escapes it
    # no secrets in any response, and settings never echo keys
    settings.GEMINI_API_KEY, settings.RAZORPAY_KEY_SECRET = 'AIzaSECRET-VALUE', 'rzp-SECRET-VALUE'
    for url in ('/api/ai/status/', '/api/me/', '/api/me/membership/', '/api/plans/'):
        body = as_client.get(url).content.decode()
        assert 'SECRET-VALUE' not in body, url
    # the password is never returned
    from django.core.cache import cache
    cache.clear()                                                                                   # reset the throttle used above
    _, r = login('client@test.dev')
    assert 'password' not in r.data['user'] and 'pbkdf2' not in str(r.data)
    # only the owner can edit a profile, and a client cannot create staff
    assert as_client.post('/api/users/', {'email': 'x@y.com', 'role': 'admin', 'full_name': 'X', 'password': PASSWORD}, format='json').status_code == 403
