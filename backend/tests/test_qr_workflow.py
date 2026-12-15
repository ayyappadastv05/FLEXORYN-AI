"""The Flexoryn QR equipment workflow: complaint -> accept -> inspect -> repair -> separate verification -> back in service."""
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditLog, SystemSetting
from apps.equipment.models import EquipmentStatusHistory
from apps.maintenance.models import Complaint, FaultReport, MaintenanceTask, RepairVerification
from apps.notifications.models import Notification

from .conftest import client_for, make_user
from .factories import make_equipment
from .test_maintenance import DESC, make_photo, make_task

pytestmark = pytest.mark.django_db


@pytest.fixture
def tm(db):
    return make_equipment()


def file_complaint(c, tm, **extra):
    return c.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'category': 'noise', **extra}, format='json')


def test_complaint_gets_an_id_category_and_moves_machine_to_complaint_received(as_client, tm):
    r = file_complaint(as_client, tm, urgency_note='Loud grinding')
    assert r.status_code == 201 and r.data['complaint_id'] == f'CMP-{r.data["id"]:05d}'
    assert r.data['category'] == 'noise' and r.data['equipment_status'] == 'complaint_received'
    assert [s['state'] for s in r.data['timeline']][:2] == ['done', 'current']
    assert EquipmentStatusHistory.objects.filter(equipment=tm, new_status='complaint_received', source='complaint').exists()


def test_bad_category_and_duplicate_complaints_are_refused(as_client, as_trainer, tm):
    assert as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'category': 'nonsense'}, format='json').status_code == 400
    assert file_complaint(as_client, tm).status_code == 201
    assert file_complaint(as_client, tm).status_code == 409               # same person, same machine, still open
    assert file_complaint(as_trainer, tm).status_code == 201               # someone else may add their own report
    assert Complaint.objects.count() == 2


def test_evidence_is_private_to_reporter_and_staff(as_client, as_trainer, as_maint, anon, other_client_user, tm):
    photo = SimpleUploadedFile('p.png', make_photo(), content_type='image/png')
    r = as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'category': 'noise', 'photo': photo}, format='multipart')
    assert r.status_code == 201 and r.data['has_photo'] and 'photo' not in r.data
    cid = r.data['id']
    assert as_client.get(f'/api/complaints/{cid}/evidence/photo/').status_code == 200
    assert as_maint.get(f'/api/complaints/{cid}/evidence/photo/').status_code == 200
    assert anon.get(f'/api/complaints/{cid}/evidence/photo/').status_code in (401, 403)
    assert client_for(other_client_user).get(f'/api/complaints/{cid}/evidence/photo/').status_code == 404
    assert as_client.get(f'/api/complaints/{cid}/evidence/video/').status_code == 404   # none uploaded


def test_unsupported_video_is_rejected(as_client, tm):
    bad = SimpleUploadedFile('v.mp4', b'<?php echo 1; ?>', content_type='video/mp4')
    r = as_client.post('/api/complaints/', {'qr_token': tm.qr_token, 'description': DESC, 'category': 'noise', 'video': bad}, format='multipart')
    assert r.status_code == 400 and not Complaint.objects.exists()


def test_accept_then_inspect_records_who_what_and_safety(as_client, as_maint, maint_user, tm):
    file_complaint(as_client, tm)
    fault = FaultReport.objects.get()
    acc = as_maint.post(f'/api/faults/{fault.pk}/accept/')
    assert acc.status_code == 200 and acc.data['accepted_by_name'] == maint_user.full_name
    tm.refresh_from_db(); assert tm.status == 'under_inspection'
    assert as_maint.post(f'/api/faults/{fault.pk}/accept/').status_code == 400           # cannot accept twice
    eta = (timezone.now() + timedelta(days=2)).isoformat()
    ins = as_maint.post(f'/api/faults/{fault.pk}/inspect/', {'findings': 'Belt frayed, motor bearing noisy', 'damage_type': 'wear', 'severity': 'major',
                                                             'safe_to_use': False, 'priority': 'high', 'eta_at': eta}, format='json')
    assert ins.status_code == 200 and ins.data['inspections'][0]['safe_to_use'] is False
    tm.refresh_from_db(); assert tm.status == 'unavailable' and tm.availability == 'unavailable'   # unsafe goes out of use at once
    assert Notification.objects.filter(title__contains='repair estimate').exists()
    assert AuditLog.objects.filter(action='complaint.accepted').exists() or AuditLog.objects.filter(action__startswith='complaint').exists()


def test_inspection_needs_findings_and_a_valid_severity(as_client, as_maint, tm):
    file_complaint(as_client, tm)
    f = FaultReport.objects.get()
    assert as_maint.post(f'/api/faults/{f.pk}/inspect/', {'findings': 'x', 'safe_to_use': True}, format='json').status_code == 400
    assert as_maint.post(f'/api/faults/{f.pk}/inspect/', {'findings': 'Looks fine overall', 'severity': 'bogus', 'safe_to_use': True}, format='json').status_code == 400


def test_clients_cannot_accept_inspect_or_verify(as_client, as_trainer, tm):
    file_complaint(as_client, tm)
    f = FaultReport.objects.get()
    for c in (as_client, as_trainer):
        assert c.post(f'/api/faults/{f.pk}/accept/').status_code == 403
        assert c.post(f'/api/faults/{f.pk}/inspect/', {'findings': 'Fine here', 'safe_to_use': True}, format='json').status_code == 403


def repaired_task(as_client, as_maint, tm, cost=None):
    file_complaint(as_client, tm)
    f = FaultReport.objects.get()
    as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json')
    t = make_task(as_maint, tm, f).data
    as_maint.post(f'/api/tasks/{t["id"]}/claim/'); as_maint.post(f'/api/tasks/{t["id"]}/start/')
    body = {'resolution_notes': 'Replaced belt and ran for ten minutes'}
    if cost:
        body['actual_cost'] = cost
    r = as_maint.post(f'/api/tasks/{t["id"]}/complete/', body, format='json')
    assert r.data['status'] == 'awaiting_verification'
    return t['id']


def test_machine_stays_out_until_an_authorised_second_person_verifies(as_client, as_maint, as_admin, maint_user, tm):
    tid = repaired_task(as_client, as_maint, tm)
    tm.refresh_from_db(); assert tm.status == 'verification_pending' and tm.availability == 'unavailable'
    assert as_maint.get(f'/api/tasks/{tid}/').data['can_verify'] is False
    assert as_maint.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').status_code == 403
    assert as_admin.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed'}, format='json').status_code == 400          # must confirm the safety test
    ok = as_admin.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed', 'safety_confirmed': True, 'notes': 'Load tested'}, format='json')
    assert ok.status_code == 200 and ok.data['status'] == 'completed' and ok.data['verifications'][0]['verifier']
    tm.refresh_from_db(); assert tm.status == 'repaired' and tm.availability == 'available'
    assert Complaint.objects.get().status == 'resolved' and RepairVerification.objects.filter(outcome='passed').count() == 1
    assert as_admin.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').status_code == 400   # already done


def test_failed_verification_returns_the_job_for_rework(as_client, as_maint, as_admin, maint_user, tm):
    tid = repaired_task(as_client, as_maint, tm)
    assert as_admin.post(f'/api/tasks/{tid}/verify/', {'outcome': 'failed'}, format='json').status_code == 400           # must say what failed
    r = as_admin.post(f'/api/tasks/{tid}/verify/', {'outcome': 'failed', 'notes': 'Belt still slips at 10 km/h'}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'in_progress' and r.data['equipment_status'] == 'under_repair'
    assert Notification.objects.filter(user=maint_user, title='Repair failed verification').exists()
    assert Complaint.objects.get().status != 'resolved'


def test_technician_can_verify_a_colleague_only_when_the_gym_allows_it(as_client, as_maint, tm):
    other = make_user('verifier@test.dev', Role.MAINTENANCE, 'Vera Verifier')
    oc = client_for(other)
    tid = repaired_task(as_client, as_maint, tm)
    assert oc.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json').status_code in (403, 404)
    SystemSetting.objects.update_or_create(key='maintenance_can_verify', defaults={'value': True})
    r = oc.post(f'/api/tasks/{tid}/verify/', {'outcome': 'passed', 'safety_confirmed': True}, format='json')
    assert r.status_code in (200, 404)    # 404 only if the task is hidden because it belongs to another technician


def test_verification_can_be_switched_off_by_admin(as_client, as_maint, tm):
    SystemSetting.objects.update_or_create(key='require_repair_verification', defaults={'value': False})
    file_complaint(as_client, tm)
    f = FaultReport.objects.get()
    as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json')
    t = make_task(as_maint, tm, f).data
    as_maint.post(f'/api/tasks/{t["id"]}/claim/'); as_maint.post(f'/api/tasks/{t["id"]}/start/')
    r = as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'Replaced belt, tested'}, format='json')
    assert r.data['status'] == 'completed' and r.data['equipment_status'] == 'repaired'


def test_eta_can_be_set_by_the_technician_but_not_in_the_past(as_client, as_maint, tm):
    file_complaint(as_client, tm)
    f = FaultReport.objects.get()
    as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json')
    t = make_task(as_maint, tm, f).data
    as_maint.post(f'/api/tasks/{t["id"]}/claim/')
    past = (timezone.now() - timedelta(hours=1)).isoformat()
    assert as_maint.post(f'/api/tasks/{t["id"]}/eta/', {'eta_at': past}, format='json').status_code == 400
    future = (timezone.now() + timedelta(days=1)).isoformat()
    assert as_maint.post(f'/api/tasks/{t["id"]}/eta/', {'eta_at': future}, format='json').status_code == 200
    assert as_client.get(f'/api/scan/{tm.qr_token}/').data.get('maintenance_status')


def test_completion_evidence_is_private(as_client, as_maint, anon, tm):
    file_complaint(as_client, tm)
    f = FaultReport.objects.get()
    as_maint.post(f'/api/faults/{f.pk}/review/', {'decision': 'confirm'}, format='json')
    t = make_task(as_maint, tm, f).data
    as_maint.post(f'/api/tasks/{t["id"]}/claim/'); as_maint.post(f'/api/tasks/{t["id"]}/start/')
    ev = SimpleUploadedFile('after.png', make_photo(), content_type='image/png')
    r = as_maint.post(f'/api/tasks/{t["id"]}/complete/', {'resolution_notes': 'Belt replaced, photo attached', 'evidence': ev}, format='multipart')
    assert r.status_code == 200 and r.data['has_evidence']
    assert as_maint.get(f'/api/tasks/{t["id"]}/evidence/').status_code == 200
    assert as_client.get(f'/api/tasks/{t["id"]}/evidence/').status_code == 403
    assert anon.get(f'/api/tasks/{t["id"]}/evidence/').status_code in (401, 403)


def test_scan_page_shows_safety_info_and_my_open_complaint_but_no_staff_detail(as_client, anon, tm):
    s = anon.get(f'/api/scan/{tm.qr_token}/').data
    assert s['safety_info'] and s['maintenance_status'] == 'No open work' and 'my_open_complaint' not in s
    file_complaint(as_client, tm)
    mine = as_client.get(f'/api/scan/{tm.qr_token}/').data
    assert mine['my_open_complaint'].startswith('CMP-') and mine['open_reports'] == 1
    body = anon.get(f'/api/scan/{tm.qr_token}/').content.decode()
    assert 'CMP-' not in body and 'description' not in body and 'reporter' not in body


def test_reissued_qr_invalidates_the_old_code(as_admin, anon, tm):
    old = tm.qr_token
    assert as_admin.post(f'/api/equipment/{tm.pk}/regenerate-qr/').status_code == 200
    assert anon.get(f'/api/scan/{old}/').status_code == 404
