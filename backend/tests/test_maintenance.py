import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageFilter

from apps.accounts.models import Role
from apps.ai import gemini
from apps.ai.imagecheck import assess_image
from apps.ai.triage import rules_triage
from apps.audit.models import AuditLog
from apps.core.utils import today
from apps.equipment.models import EquipmentStatusHistory
from apps.maintenance.models import Complaint, FaultReport, MaintenanceHistory, MaintenanceRiskAssessment, MaintenanceTask, PreventiveSchedule
from apps.maintenance.services import generate_due_tasks
from apps.notifications.models import Notification

from .conftest import client_for, make_user
from .factories import make_equipment, make_part

pytestmark = pytest.mark.django_db

DESC = 'The treadmill belt keeps slipping and the motor makes a grinding noise when I speed up.'


@pytest.fixture
def tm(db):
    return make_equipment()


@pytest.fixture
def maint2(db):
    u = make_user('maint2@test.dev', Role.MAINTENANCE, 'Meena Maintenance')
    return u, client_for(u)


def report(c, tm, desc=DESC, **extra):
    return c.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': desc, **extra}, format='json')


def confirmed_fault(as_maint, tm, as_client=None, category=None):
    r = report(as_client, tm)
    assert r.status_code == 201, r.data
    fault = FaultReport.objects.get(complaint_id=r.data['id'])
    d = {'decision': 'confirm'} if not category else {'decision': 'modify', 'category': category}
    assert as_maint.post(f'/api/faults/{fault.pk}/review/', d, format='json').status_code == 200
    return fault


# ---------------------------------------------------------------- complaints and AI triage

def test_complaint_from_qr_creates_fault_with_rule_suggestion(as_client, as_maint, tm, admin_user, maint_user, client_user):
    r = report(as_client, tm)
    assert r.status_code == 201 and r.data['progress'] == 'Waiting for maintenance to look at it'
    fault = FaultReport.objects.get()
    assert fault.ai_source == 'rules' and fault.ai_category in ('belt_motor', 'noise_vibration') and fault.confirmation_status == 'pending'
    assert Notification.objects.filter(user=maint_user, category='complaint').exists() and Notification.objects.filter(user=admin_user, category='complaint').exists()
    assert Notification.objects.filter(user=client_user, title__contains='received').exists()
    tm.refresh_from_db()
    assert tm.status == 'complaint_received'  # flagged for inspection, but still not out of use: only staff can take a machine out
    assert tm.availability == 'limited' and r.data['complaint_id'].startswith('CMP-')
    assert MaintenanceHistory.objects.filter(kind='complaint').exists()


def test_reporter_does_not_see_ai_internals_but_staff_do(as_client, as_maint, tm):
    report(as_client, tm)
    body = as_client.get('/api/complaints/').content.decode()
    assert 'ai_' not in body and 'confidence' not in body
    assert as_client.get('/api/faults/').status_code == 403
    f = as_maint.get('/api/faults/').data['results'][0]
    assert f['ai_source'] == 'rules' and 'Not a diagnosis' in f['disclaimer'] and f['reporter_name'] == 'Chitra Client'


def test_complaints_are_private_to_reporter(as_client, as_trainer, other_client_user, as_maint, tm):
    report(as_client, tm)
    assert len(as_client.get('/api/complaints/').data['results']) == 1
    assert as_trainer.get('/api/complaints/').data['results'] == []
    other = client_for(other_client_user)
    assert other.get('/api/complaints/').data['results'] == []
    cid = Complaint.objects.get().pk
    assert other.get(f'/api/complaints/{cid}/').status_code == 404
    assert len(as_maint.get('/api/complaints/').data['results']) == 1


def test_maintenance_cannot_file_complaints(as_maint, tm):
    assert report(as_maint, tm).status_code == 403


def test_complaint_validation(as_client, as_maint, tm):
    assert report(as_client, tm, 'broken').status_code == 400
    assert as_client.post('/api/complaints/', {'qr_token': 'nope', 'description': DESC}, format='json').status_code == 400
    assert as_client.post('/api/complaints/', {'equipment': tm.pk, 'description': DESC}, format='json').status_code == 201
    assert report(as_client, tm).status_code == 409  # duplicate while the first complaint is still open
    tm.status = 'retired'; tm.save()
    assert report(as_client, tm, 'A different problem that is long enough').status_code == 400


def test_safety_wording_raises_priority(as_client, tm):
    report(as_client, tm, 'There was smoke and a burning smell coming from the motor cover!')
    f = FaultReport.objects.get()
    assert f.ai_priority == 'critical' and f.ai_safety_note and f.ai_category == 'electrical'


def test_rules_triage_unclear_text_is_honest():
    r = rules_triage('Something seems off with this thing today')
    assert r['category'] == 'unknown' and r['confidence'] <= 0.3 and 'needs inspection' in r['possible_causes'][0].lower()
    assert rules_triage('The display is blank and buttons do nothing')['category'] == 'display_console'
    assert rules_triage('Cable looks frayed near the pulley')['category'] == 'cable_pulley'


def test_gemini_suggestion_used_when_available(as_client, tm, settings, monkeypatch):
    settings.GEMINI_API_KEY = 'test-key'
    seen = {}

    def fake(system, prompt, image_bytes=None, **kw):
        seen.update(system=system, prompt=prompt, image=image_bytes)
        return {'category': 'belt_motor', 'priority': 'medium', 'confidence': 0.72, 'reasoning': 'Slipping belt', 'possible_causes': ['Belt tension'], 'safety_note': ''}
    monkeypatch.setattr(gemini, 'generate_json', fake)
    report(as_client, tm)
    f = FaultReport.objects.get()
    assert f.ai_source == 'gemini' and f.ai_category == 'belt_motor' and f.ai_confidence == 0.72
    assert 'cannot see internal parts' in seen['system'] and 'Treadmill 1' in seen['prompt']


@pytest.mark.parametrize('bad', [{'category': 'made_up', 'priority': 'low'}, {'category': 'mechanical', 'priority': 'urgent!!'}, 'not a dict'])
def test_gemini_garbage_falls_back_to_rules(as_client, tm, settings, monkeypatch, bad):
    settings.GEMINI_API_KEY = 'test-key'
    monkeypatch.setattr(gemini, 'generate_json', lambda *a, **k: bad)
    assert report(as_client, tm).status_code == 201
    assert FaultReport.objects.get().ai_source == 'rules'


def test_gemini_outage_falls_back_to_rules(as_client, tm, settings, monkeypatch):
    settings.GEMINI_API_KEY = 'test-key'
    def boom(*a, **k): raise gemini.GeminiUnavailable('down')
    monkeypatch.setattr(gemini, 'generate_json', boom)
    assert report(as_client, tm).status_code == 201 and FaultReport.objects.get().ai_source == 'rules'


def test_gemini_cannot_downgrade_a_clear_hazard(as_client, tm, settings, monkeypatch):
    settings.GEMINI_API_KEY = 'test-key'
    monkeypatch.setattr(gemini, 'generate_json', lambda *a, **k: {'category': 'cosmetic', 'priority': 'low', 'confidence': 0.9, 'reasoning': 'fine', 'possible_causes': [], 'safety_note': ''})
    report(as_client, tm, 'I saw sparks and smoke come out near the plug when it started')
    f = FaultReport.objects.get()
    assert f.ai_source == 'gemini' and f.ai_priority in ('high', 'critical') and f.ai_safety_note


def test_ai_switch_in_settings_disables_gemini(as_client, as_admin, tm, settings, monkeypatch):
    settings.GEMINI_API_KEY = 'test-key'
    called = []
    monkeypatch.setattr(gemini, 'generate_json', lambda *a, **k: called.append(1))
    as_admin.patch('/api/admin/settings/ai_enabled/', {'value': False}, format='json')
    report(as_client, tm)
    assert not called and FaultReport.objects.get().ai_source == 'rules'


def make_photo(blur=False, size=(900, 700)):
    import random
    rnd = random.Random(1)
    img = Image.new('RGB', size)
    px = img.load()
    for x in range(0, size[0]):
        for y in range(0, size[1]):
            px[x, y] = (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)) if not blur else (128, 128, 128)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(8))
    buf = io.BytesIO(); img.save(buf, 'PNG')
    return buf.getvalue()


def test_image_quality_check_flags_blur_dark_and_small():
    assert assess_image(make_photo())['ok'] is True
    blurry = assess_image(make_photo(blur=True))
    assert blurry['ok'] is False and any('blurry' in w for w in blurry['warnings'])
    tiny = io.BytesIO(); Image.new('RGB', (100, 100), (10, 10, 10)).save(tiny, 'PNG')
    t = assess_image(tiny.getvalue())
    assert any('small' in w for w in t['warnings']) and any('dark' in w for w in t['warnings'])
    assert assess_image(b'not an image')['ok'] is False


def test_complaint_with_photo_stores_quality_and_never_claims_diagnosis(as_client, as_maint, tm):
    photo = SimpleUploadedFile('p.png', make_photo(blur=True), content_type='image/png')
    r = as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'photo': photo}, format='multipart')
    assert r.status_code == 201 and r.data['has_photo'] and 'photo' not in r.data
    f = FaultReport.objects.get()
    assert f.image_quality['ok'] is False and f.image_quality['warnings']
    bad = SimpleUploadedFile('p.png', b'GIF89a not really', content_type='image/png')
    assert as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': 'Another long enough description', 'photo': bad}, format='multipart').status_code == 400


# ---------------------------------------------------------------- staff review

def test_review_confirm_modify_reject(as_client, as_maint, as_trainer, tm, client_user):
    report(as_client, tm)
    f = FaultReport.objects.get()
    assert as_trainer.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json').status_code == 403
    assert as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'reject'}, format='json').status_code == 400  # reject needs a reason
    assert as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'modify'}, format='json').status_code == 400
    r = as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'modify', 'category': 'cable_pulley', 'priority': 'high', 'notes': 'Found frayed cable'}, format='json')
    assert r.status_code == 200 and r.data['final_category'] == 'cable_pulley' and r.data['ai_category'] != 'cable_pulley' and r.data['confirmation_status'] == 'modified'
    assert r.data['confirmed_by_name'] == 'Mani Maintenance'
    assert Complaint.objects.get().status == 'in_review'
    assert as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json').status_code == 400  # already reviewed
    assert AuditLog.objects.filter(action='fault.modify').exists()


def test_reject_dismisses_complaint_and_tells_reporter(as_client, as_maint, tm, client_user):
    report(as_client, tm)
    f = FaultReport.objects.get()
    as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'reject', 'notes': 'Belt tension is fine, checked'}, format='json')
    c = Complaint.objects.get()
    assert c.status == 'dismissed' and 'checked' in c.resolution_note
    assert as_client.get('/api/complaints/').data['results'][0]['progress'] == 'No fault found'
    assert Notification.objects.filter(user=client_user, title='Update on your complaint', message__contains='no fault').exists()


# ---------------------------------------------------------------- tasks, repair flow, approval

def make_task(as_maint, tm, fault=None, **extra):
    body = {'equipment': tm.pk, 'title': 'Replace belt', 'priority': 'high', 'task_type': 'repair', **extra}
    if fault:
        body['fault_report'] = fault.pk
    return as_maint.post('/api/tasks/', body, format='json')


def test_task_needs_a_reviewed_fault(as_client, as_maint, tm):
    report(as_client, tm)
    f = FaultReport.objects.get()
    assert make_task(as_maint, tm, f).status_code == 400
    as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json')
    assert make_task(as_maint, tm, f).status_code == 201
    other = make_equipment('TM-02', 'T2')
    assert make_task(as_maint, other, f).status_code == 400  # fault belongs to another machine


def test_full_repair_flow_returns_machine_and_closes_complaint(as_client, as_maint, as_admin, tm, client_user, trainer_user):
    fault = confirmed_fault(as_maint, tm, as_client)
    t = make_task(as_maint, tm, fault).data
    assert t['status'] == 'open'
    assert as_maint.post(f'/api/tasks/{t["id"]}/claim/').data['status'] == 'assigned'
    started = as_maint.post(f'/api/tasks/{t["id"]}/start/').data
    assert started['status'] == 'in_progress' and started['equipment_status'] == 'under_repair'
    assert EquipmentStatusHistory.objects.filter(equipment=tm, new_status='under_repair', source='repair').exists()
    assert as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'x'}, format='json').status_code == 400
    done = as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'Replaced belt and tensioned', 'actual_cost': '900'}, format='json')
    assert done.status_code == 200 and done.data['status'] == 'awaiting_verification' and done.data['equipment_status'] == 'verification_pending'
    assert Complaint.objects.get().status != 'resolved'          # nothing is closed until someone else has checked the machine
    assert as_maint.post(f'/api/tasks/{t["id"]}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').status_code == 403   # the technician cannot sign off their own work
    done = as_admin.post(f'/api/tasks/{t["id"]}/verify/', {'outcome': 'passed', 'safety_confirmed': True, 'notes': 'Ran at three speeds'}, format='json')
    assert done.status_code == 200 and done.data['status'] == 'completed' and done.data['equipment_status'] == 'repaired'
    assert Complaint.objects.get().status == 'resolved'
    assert Notification.objects.filter(user=client_user, title__contains='resolved').exists()
    assert Notification.objects.filter(user=trainer_user, title__contains='back in service').exists()
    kinds = {h['type'] for h in as_maint.get(f'/api/equipment/{tm.pk}/timeline/').data}
    assert {'complaint', 'fault', 'task', 'repair', 'status'} <= kinds
    assert AuditLog.objects.filter(action='task.completed').exists()


def test_start_requires_ownership(as_maint, maint2, as_admin, tm):
    other_user, other = maint2
    t = make_task(as_maint, tm).data
    as_maint.post(f'/api/tasks/{t["id"]}/claim/')
    assert other.get(f'/api/tasks/{t["id"]}/').status_code == 404  # assigned elsewhere, so not even visible
    assert other.post(f'/api/tasks/{t["id"]}/start/').status_code == 404
    assert as_admin.post(f'/api/tasks/{t["id"]}/start/').status_code == 200


def test_technician_cannot_assign_to_others_but_admin_can(as_maint, maint2, as_admin, tm):
    other_user, other = maint2
    staff2 = other_user.maintenance_profile.pk
    t = make_task(as_maint, tm).data
    assert as_maint.post(f'/api/tasks/{t["id"]}/assign/', {'staff': staff2}, format='json').status_code == 400
    assert make_task(as_maint, tm, assigned_to=staff2).status_code == 403
    r = as_admin.post(f'/api/tasks/{t["id"]}/assign/', {'staff': staff2}, format='json')
    assert r.status_code == 200 and r.data['assigned_to_name'] == 'Meena Maintenance'
    assert Notification.objects.filter(user=other_user, title='Task assigned to you').exists()
    assert as_maint.get(f'/api/tasks/{t["id"]}/').status_code == 404


def test_maintenance_sees_own_and_unassigned_tasks_only(as_maint, maint2, as_admin, tm):
    other_user, other = maint2
    a = make_task(as_maint, tm, title='mine').data
    as_maint.post(f'/api/tasks/{a["id"]}/claim/')
    b = make_task(as_maint, tm, title='open one').data
    c = make_task(as_admin, tm, title='theirs', assigned_to=other_user.maintenance_profile.pk).data
    titles = {x['title'] for x in as_maint.get('/api/tasks/').data['results']}
    assert titles == {'mine', 'open one'}
    assert {x['title'] for x in as_admin.get('/api/tasks/').data['results']} == {'mine', 'open one', 'theirs'}
    assert {x['title'] for x in as_maint.get('/api/tasks/?mine=1').data['results']} == {'mine'}


def test_client_and_trainer_cannot_touch_maintenance_endpoints(as_client, as_trainer, tm):
    for c in (as_client, as_trainer):
        for url in ('/api/tasks/', '/api/faults/', '/api/spare-parts/', '/api/risk/', '/api/maintenance-history/', '/api/preventive-schedules/'):
            assert c.get(url).status_code == 403, url
        assert c.post('/api/tasks/', {'equipment': tm.pk, 'title': 'x'}, format='json').status_code == 403


def test_expensive_repair_waits_for_admin_and_machine_stays_down(as_client, as_maint, as_admin, tm, admin_user):
    t = make_task(as_maint, tm, title='Replace motor').data
    as_maint.post(f'/api/tasks/{t["id"]}/start/')
    r = as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'New motor fitted', 'actual_cost': '18000'}, format='json')
    assert r.data['status'] == 'awaiting_approval' and r.data['approval_status'] == 'pending' and r.data['equipment_status'] == 'under_repair'
    assert Notification.objects.filter(user=admin_user, title='Repair needs your approval').exists()
    assert as_maint.post(f'/api/tasks/{t["id"]}/decide/', {'approve': True}, format='json').status_code == 403
    assert as_admin.post(f'/api/tasks/{t["id"]}/decide/', {'approve': False}, format='json').status_code == 400  # must explain
    back = as_admin.post(f'/api/tasks/{t["id"]}/decide/', {'approve': False, 'note': 'Need the invoice'}, format='json')
    assert back.data['status'] == 'in_progress' and back.data['approval_status'] == 'rejected'
    as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'Invoice attached', 'actual_cost': '18000'}, format='json')
    ok = as_admin.post(f'/api/tasks/{t["id"]}/decide/', {'approve': True, 'note': 'Approved'}, format='json')
    assert ok.data['status'] == 'awaiting_verification' and ok.data['equipment_status'] == 'verification_pending' and ok.data['approval_status'] == 'approved'
    assert as_admin.post(f'/api/tasks/{t["id"]}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').data['equipment_status'] == 'repaired'
    assert AuditLog.objects.filter(action='task.approved').exists() and MaintenanceHistory.objects.filter(kind='approval').count() == 2


def test_approval_threshold_is_an_admin_setting(as_maint, as_admin, tm):
    as_admin.patch('/api/admin/settings/repair_approval_threshold/', {'value': 100}, format='json')
    t = make_task(as_maint, tm).data
    as_maint.post(f'/api/tasks/{t["id"]}/start/')
    r = as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'Fixed it up', 'actual_cost': '500'}, format='json')
    assert r.data['status'] == 'awaiting_approval'


def test_two_tasks_machine_returns_only_when_both_done(as_maint, tm):
    a = make_task(as_maint, tm, title='A').data
    b = make_task(as_maint, tm, title='B').data
    for t in (a, b):
        as_maint.post(f'/api/tasks/{t["id"]}/start/')
    as_maint.post(f'/api/tasks/{a["id"]}/complete/', {'resolution_notes': 'Done with A'}, format='json')
    tm.refresh_from_db()
    assert tm.status in ('under_repair', 'verification_pending')   # B is still being worked on, so the machine is not back yet
    as_maint.post(f'/api/tasks/{b["id"]}/complete/', {'resolution_notes': 'Done with B'}, format='json')
    tm.refresh_from_db()
    assert tm.status == 'verification_pending'                      # both done, now waiting for the safety check


def test_cancel_task_restores_machine_and_needs_reason(as_maint, tm):
    t = make_task(as_maint, tm).data
    as_maint.post(f'/api/tasks/{t["id"]}/start/')
    assert as_maint.post(f'/api/tasks/{t["id"]}/cancel/', {'reason': ''}, format='json').status_code == 400
    assert as_maint.post(f'/api/tasks/{t["id"]}/cancel/', {'reason': 'Duplicate of another job'}, format='json').data['status'] == 'cancelled'
    tm.refresh_from_db()
    assert tm.status == 'repaired'
    assert as_maint.post(f'/api/tasks/{t["id"]}/start/').status_code == 400  # closed


def test_hold_for_parts_then_resume(as_maint, tm):
    t = make_task(as_maint, tm).data
    assert as_maint.post(f'/api/tasks/{t["id"]}/hold/', {}, format='json').status_code == 400  # not started
    as_maint.post(f'/api/tasks/{t["id"]}/start/')
    assert as_maint.post(f'/api/tasks/{t["id"]}/hold/', {'note': 'Belt on order'}, format='json').data['status'] == 'awaiting_parts'
    assert as_maint.post(f'/api/tasks/{t["id"]}/start/').data['status'] == 'in_progress'


def test_spare_parts_stock_and_cost(as_maint, as_admin, admin_user, tm):
    part = make_part(qty=3, cost='1200')
    t = make_task(as_maint, tm).data
    as_maint.post(f'/api/tasks/{t["id"]}/start/')
    r = as_maint.post(f'/api/tasks/{t["id"]}/use-part/', {'part': part.pk, 'quantity': 2}, format='json')
    assert r.status_code == 200 and Decimal(str(r.data['actual_cost'])) == Decimal('2400.00') and r.data['parts'][0]['quantity'] == 2
    part.refresh_from_db()
    assert part.quantity == 1
    assert Notification.objects.filter(user=admin_user, title='Spare part running low').exists()
    assert as_maint.post(f'/api/tasks/{t["id"]}/use-part/', {'part': part.pk, 'quantity': 5}, format='json').status_code == 400
    part.refresh_from_db()
    assert part.quantity == 1  # nothing was taken by the failed attempt
    assert as_maint.delete(f'/api/spare-parts/{part.pk}/').status_code == 403
    assert as_admin.delete(f'/api/spare-parts/{part.pk}/').status_code == 400  # used on a task, kept for the record
    assert len(as_maint.get('/api/spare-parts/?low=1').data['results']) == 1


def test_preventive_schedule_generates_one_task_and_rolls_forward(as_maint, tm):
    s = PreventiveSchedule.objects.create(equipment=tm, title='Quarterly lubrication', interval_days=90, next_due=today() - timedelta(days=1))
    made = generate_due_tasks()
    assert len(made) == 1 and made[0].task_type == 'preventive'
    assert generate_due_tasks() == []  # idempotent while one is open
    as_maint.post(f'/api/tasks/{made[0].pk}/start/')
    as_maint.post(f'/api/tasks/{made[0].pk}/complete/', {'resolution_notes': 'Lubricated deck and rollers'}, format='json')
    s.refresh_from_db()
    assert s.last_done == today() and s.next_due == today() + timedelta(days=90)
    tm.refresh_from_db()
    assert tm.status == 'operational'


def test_retired_machine_cannot_get_tasks(as_maint, tm):
    tm.status = 'retired'; tm.save()
    assert make_task(as_maint, tm).status_code == 400


# ---------------------------------------------------------------- risk scoring

def test_new_machine_scores_low_with_no_invented_factors(as_maint, tm):
    from apps.maintenance.risk import assess_equipment
    a = assess_equipment(tm)
    assert a.level == 'low' and a.score < 35 and a.model_version == 'rules-v1'
    assert all(f['points'] > 0 and f['detail'] for f in a.factors)


def test_risk_score_rises_with_evidence_and_is_explained(as_maint, as_client, tm):
    from apps.maintenance.risk import assess_equipment
    tm.installed_on = today() - timedelta(days=365 * 8); tm.save()
    base = assess_equipment(tm).score
    for i in range(3):
        c = Complaint.objects.create(equipment=tm, reporter=None, reporter_role='client', description=f'issue {i} with the belt slipping')
        FaultReport.objects.create(equipment=tm, complaint=c, description='belt slipping', ai_category='belt_motor', confirmation_status='confirmed',
                                   confirmed_category='belt_motor', confirmed_priority='high')
    a = assess_equipment(tm)
    names = [f['name'] for f in a.factors]
    assert a.score > base + 30 and a.level in ('medium', 'high')
    assert 'Same fault type recurring' in names and 'Complaints in the last 90 days' in names and 'Age of the machine' in names
    assert sum(f['points'] for f in a.factors) >= a.score - 1 and a.factors[0]['points'] >= a.factors[-1]['points']


def test_high_risk_creates_inspection_task_and_alerts_once(as_maint, tm, admin_user, maint_user):
    from apps.maintenance.risk import assess_equipment
    tm.installed_on = today() - timedelta(days=365 * 9); tm.status = 'maintenance_required'; tm.save()
    for i in range(4):
        c = Complaint.objects.create(equipment=tm, reporter=None, reporter_role='client', description=f'issue number {i} again')
        FaultReport.objects.create(equipment=tm, complaint=c, description='x', confirmation_status='confirmed', confirmed_category='mechanical', confirmed_priority='high')
    a = assess_equipment(tm, create_alerts=True)
    assert a.level == 'high'
    tasks = MaintenanceTask.objects.filter(equipment=tm, task_type='inspection')
    assert tasks.count() == 1 and 'not a diagnosis' in tasks[0].description
    assert Notification.objects.filter(user=admin_user, category='risk').exists()
    assess_equipment(tm, create_alerts=True)
    assert MaintenanceTask.objects.filter(equipment=tm, task_type='inspection').count() == 1
    tm.refresh_from_db()
    assert tm.status == 'maintenance_required'  # an alert never changes status by itself


def test_risk_endpoints_and_honest_labelling(as_maint, as_admin, as_client, tm):
    make_equipment('TM-02', 'T2')
    r = as_maint.post('/api/risk/refresh/')
    assert r.status_code == 200 and r.data['scored'] == 2 and 'not machine learning' in r.data['note']
    rows = as_maint.get('/api/risk/').data
    assert len(rows) == 2 and rows[0]['score'] >= rows[1]['score']
    hist = as_maint.get(f'/api/equipment/{tm.pk}/risk/').data
    assert hist and 'not machine learning' in hist[0]['note']
    assert as_client.get('/api/risk/').status_code == 403 and as_client.post('/api/risk/refresh/').status_code == 403


def test_risk_thresholds_are_settings(as_admin, tm):
    from apps.maintenance.risk import assess_equipment, level_for
    assert level_for(40) == 'medium'
    as_admin.patch('/api/admin/settings/risk_medium_threshold/', {'value': 45}, format='json')
    assert level_for(40) == 'low'


def test_run_maintenance_checks_command(tm):
    from django.core.management import call_command
    PreventiveSchedule.objects.create(equipment=tm, title='Check', interval_days=30, next_due=today())
    out = io.StringIO()
    call_command('run_maintenance_checks', stdout=out)
    assert '1 preventive tasks created' in out.getvalue() and MaintenanceRiskAssessment.objects.count() == 1


def test_maintenance_history_listing(as_maint, as_client, tm):
    report(as_client, tm)
    rows = as_maint.get(f'/api/maintenance-history/?equipment={tm.pk}').data['results']
    assert rows and rows[0]['equipment_code'] == 'TM-01'


def test_status_is_restored_even_when_the_task_holds_a_stale_equipment_object(maint_user, admin_user, tm):
    """Regression: a service-layer caller that reuses one Equipment instance must still get the machine back in service."""
    from apps.maintenance import services as mt
    task = mt.create_task(maint_user, tm, 'Replace belt', 'repair', 'medium', assigned_to=maint_user.maintenance_profile)
    assert task.equipment is tm
    mt.start_task(maint_user, task)
    assert tm.status == 'operational'                      # the instance we hold is stale on purpose
    mt.complete_task(maint_user, task, 'Belt replaced and tested.', actual_cost=500)
    tm.refresh_from_db()
    assert tm.status == 'verification_pending'
    mt.verify_repair(admin_user, task, 'passed', 'Test run fine', True)
    tm.refresh_from_db()
    assert tm.status == 'repaired'                                   # a different person verified it, so it is back in service
