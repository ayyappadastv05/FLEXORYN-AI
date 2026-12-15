import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.audit.models import AuditLog
from apps.equipment.models import Equipment, EquipmentStatusHistory
from apps.notifications.models import Notification

from .conftest import client_for
from .factories import make_equipment

pytestmark = pytest.mark.django_db


@pytest.fixture
def tm(db):
    return make_equipment()


def png(size=(800, 600), color=(120, 130, 140), name='photo.png'):
    buf = io.BytesIO()
    Image.new('RGB', size, color).save(buf, 'PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


def test_staff_create_equipment_clients_cannot(as_maint, as_client, as_trainer, as_admin):
    body = {'code': 'bp-01', 'name': 'Bench Press 1', 'equipment_type': 'bench_press', 'brand': 'Cybex', 'location': 'Free weights'}
    for c in (as_client, as_trainer):
        assert c.post('/api/equipment/', body, format='json').status_code == 403
    r = as_maint.post('/api/equipment/', body, format='json')
    assert r.status_code == 201 and r.data['code'] == 'BP-01' and r.data['status'] == 'operational' and r.data['qr_url'].startswith('http')
    assert as_admin.post('/api/equipment/', body, format='json').status_code == 400  # duplicate code
    assert as_maint.post('/api/equipment/', {**body, 'code': 'X', 'equipment_type': 'spaceship'}, format='json').status_code == 400
    assert AuditLog.objects.filter(action='equipment.created').exists()


def test_status_cannot_be_set_through_edit(as_maint, tm):
    r = as_maint.patch(f'/api/equipment/{tm.pk}/', {'status': 'retired', 'name': 'Renamed'}, format='json')
    tm.refresh_from_db()
    assert r.status_code == 200 and tm.status == 'operational' and tm.name == 'Renamed'


def test_clients_see_limited_fields_only(as_client, as_maint, tm):
    tm.serial_number, tm.purchase_cost, tm.notes = 'SN-999', 90000, 'motor brushes are worn'
    tm.save()
    pub = as_client.get(f'/api/equipment/{tm.pk}/').data
    assert 'serial_number' not in pub and 'purchase_cost' not in pub and 'notes' not in pub and 'qr_url' not in pub
    assert pub['availability'] == 'available'
    full = as_maint.get(f'/api/equipment/{tm.pk}/').data
    assert full['serial_number'] == 'SN-999' and full['qr_url']


def test_retired_equipment_hidden_from_members(as_client, as_trainer, as_maint, tm):
    make_equipment('OLD-1', 'Old bike', 'stationary_bike', status='retired')
    assert [e['code'] for e in as_client.get('/api/equipment/').data['results']] == ['TM-01']
    assert len(as_maint.get('/api/equipment/').data['results']) == 2


def test_only_staff_change_status_and_history_is_written(as_client, as_trainer, as_maint, tm):
    for c in (as_client, as_trainer):
        assert c.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'unavailable', 'reason': 'x'}, format='json').status_code == 403
    r = as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'under_repair', 'reason': 'Belt snapped'}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'under_repair' and r.data['availability'] == 'unavailable'
    h = EquipmentStatusHistory.objects.get()
    assert (h.old_status, h.new_status, h.reason) == ('operational', 'under_repair', 'Belt snapped') and h.changed_by.email == 'maint@test.dev'
    assert AuditLog.objects.filter(action='equipment.status_changed').exists()


def test_status_needs_reason_and_rejects_noops_and_unknown(as_maint, tm):
    assert as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'unavailable'}, format='json').status_code == 400
    assert as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'operational', 'reason': 'x'}, format='json').status_code == 400
    assert as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'on_fire', 'reason': 'x'}, format='json').status_code == 400


def test_availability_classes(as_maint, tm):
    expect = {'maintenance_required': 'limited', 'under_inspection': 'unavailable', 'under_repair': 'unavailable', 'unavailable': 'unavailable', 'repaired': 'available', 'operational': 'available'}
    for status, klass in expect.items():
        r = as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': status, 'reason': 'test'}, format='json')
        assert r.status_code == 200 and r.data['availability'] == klass, status


def test_retired_is_final_for_staff_but_admin_can_reinstate(as_maint, as_admin, tm):
    assert as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'retired', 'reason': 'End of life'}, format='json').status_code == 200
    assert as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'operational', 'reason': 'oops'}, format='json').status_code == 400
    assert as_admin.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'operational', 'reason': 'Refurbished'}, format='json').status_code == 200


def test_unavailable_status_notifies_staff_and_back_in_service_notifies_members(as_maint, tm, client_user, trainer_user, maint_user, admin_user):
    as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'unavailable', 'reason': 'Console dead'}, format='json')
    assert Notification.objects.filter(user=admin_user, category='equipment').exists()
    assert Notification.objects.filter(user=trainer_user, category='equipment').exists()
    as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'repaired', 'reason': 'New console'}, format='json')
    assert Notification.objects.filter(user=client_user, title__contains='back in service').exists()


def test_qr_image_is_png_staff_only_and_encodes_token_not_id(as_maint, as_client, tm):
    assert as_client.get(f'/api/equipment/{tm.pk}/qr/').status_code == 403
    r = as_maint.get(f'/api/equipment/{tm.pk}/qr/?download=1')
    assert r.status_code == 200 and r['Content-Type'] == 'image/png' and r.content[:8] == b'\x89PNG\r\n\x1a\n'
    assert 'attachment' in r['Content-Disposition']
    from apps.equipment.services import scan_url
    assert tm.qr_token in scan_url(tm) and f'/{tm.pk}' not in scan_url(tm).split('/scan/')[1]
    assert len(tm.qr_token) >= 30


def test_qr_tokens_are_unique_and_regeneration_invalidates_old(as_maint, anon, tm):
    other = make_equipment('TM-02', 'Treadmill 2')
    assert tm.qr_token != other.qr_token
    old = tm.qr_token
    assert anon.get(f'/api/scan/{old}/').status_code == 200
    r = as_maint.post(f'/api/equipment/{tm.pk}/regenerate-qr/')
    assert r.status_code == 200
    assert anon.get(f'/api/scan/{old}/').status_code == 404
    tm.refresh_from_db()
    assert anon.get(f'/api/scan/{tm.qr_token}/').status_code == 200
    assert AuditLog.objects.filter(action='equipment.qr_regenerated').exists()


def test_public_scan_shows_status_but_nothing_sensitive(anon, tm):
    tm.serial_number, tm.notes, tm.purchase_cost = 'SN-1', 'secret note', 5000
    tm.save()
    r = anon.get(f'/api/scan/{tm.qr_token}/')
    assert r.status_code == 200 and r.data['status_label'] == 'Available' and r.data['safety_info'] and 'serial' not in r.data and r.data['can_report'] is False
    body = r.content.decode()
    for secret in ('SN-1', 'secret note', '5000', 'serial', 'notes'):
        assert secret not in body
    assert 'id' not in r.data and r.data['login_required_for_actions'] is True


def test_scan_unknown_token_and_guessing(anon, tm):
    assert anon.get('/api/scan/not-a-real-token/').status_code == 404
    assert anon.get(f'/api/scan/{tm.pk}/').status_code == 404  # ids are not tokens


def test_scan_content_by_role(as_client, as_trainer, as_maint, tm):
    c = as_client.get(f'/api/scan/{tm.qr_token}/').data
    assert c['can_report'] is True and c['can_log_usage'] is True and 'recent_history' not in c and 'risk' not in c
    t = as_trainer.get(f'/api/scan/{tm.qr_token}/').data
    assert t['can_report'] is True and 'recent_history' not in t
    m = as_maint.get(f'/api/scan/{tm.qr_token}/').data
    assert m['can_change_status'] is True and m['id'] == tm.pk and 'open_tasks' in m and 'recent_history' in m


def test_scan_shows_notice_when_out_of_use(as_maint, as_client, tm):
    as_maint.post(f'/api/equipment/{tm.pk}/set-status/', {'status': 'under_repair', 'reason': 'Motor'}, format='json')
    d = as_client.get(f'/api/scan/{tm.qr_token}/').data
    assert d['availability'] == 'unavailable' and 'out of use' in d['notice']
    assert as_client.post(f'/api/scan/{tm.qr_token}/usage/', {'minutes': 20}, format='json').status_code == 400


def test_usage_logging_from_scan(as_client, as_maint, as_trainer, tm, client_user):
    assert as_client.post(f'/api/scan/{tm.qr_token}/usage/', {'minutes': 25}, format='json').status_code == 201
    assert as_client.post(f'/api/scan/{tm.qr_token}/usage/', {'minutes': 0}, format='json').status_code == 400
    assert as_client.post(f'/api/scan/{tm.qr_token}/usage/', {'minutes': 9999}, format='json').status_code == 400
    assert as_maint.post(f'/api/scan/{tm.qr_token}/usage/', {'minutes': 5}, format='json').status_code == 403
    rows = as_maint.get(f'/api/equipment/{tm.pk}/usage/').data
    assert len(rows) == 1 and rows[0]['minutes'] == 25 and rows[0]['user_name'] == 'Chitra Client'
    assert as_client.get(f'/api/equipment/{tm.pk}/usage/').status_code == 403


def test_inspection_records_history_and_can_set_status(as_maint, as_client, tm):
    r = as_maint.post(f'/api/equipment/{tm.pk}/inspections/', {'result': 'attention', 'notes': 'Belt fraying',
                                                              'checklist': [{'item': 'Belt', 'ok': False}, {'item': 'Console', 'ok': True}],
                                                              'set_status': 'maintenance_required'}, format='json')
    assert r.status_code == 201
    tm.refresh_from_db()
    assert tm.status == 'maintenance_required'
    assert EquipmentStatusHistory.objects.get().source == 'inspection'
    assert as_maint.post(f'/api/equipment/{tm.pk}/inspections/', {'result': 'pass', 'checklist': [{'item': 'x'}]}, format='json').status_code == 400
    assert as_client.get(f'/api/equipment/{tm.pk}/inspections/').status_code == 403
    tl = as_maint.get(f'/api/equipment/{tm.pk}/timeline/').data
    kinds = {row['type'] for row in tl}
    assert {'inspection', 'status'} <= kinds


def test_summary_counts_come_from_real_rows(as_client, as_maint, tm):
    make_equipment('TM-02', 'T2', status='under_repair')
    make_equipment('TM-03', 'T3', status='maintenance_required')
    d = as_client.get('/api/equipment/summary/').data
    assert d['total'] == 3 and d['availability'] == {'available': 1, 'limited': 1, 'unavailable': 1}


def test_equipment_filters_and_search(as_maint):
    make_equipment('TM-01', 'Treadmill 1'); make_equipment('BP-01', 'Bench A', 'bench_press', location='Free weights')
    assert len(as_maint.get('/api/equipment/?equipment_type=bench_press').data['results']) == 1
    assert len(as_maint.get('/api/equipment/?search=treadmill').data['results']) == 1
    assert len(as_maint.get('/api/equipment/?status=operational').data['results']) == 2


def test_equipment_photo_validation(as_maint):
    body = {'code': 'R-1', 'name': 'Rower', 'equipment_type': 'rowing_machine'}
    ok = as_maint.post('/api/equipment/', {**body, 'photo': png()}, format='multipart')
    assert ok.status_code == 201 and ok.data['photo']
    fake = SimpleUploadedFile('evil.png', b'<?php echo 1;', content_type='image/png')
    assert as_maint.post('/api/equipment/', {**body, 'code': 'R-2', 'photo': fake}, format='multipart').status_code == 400
    exe = SimpleUploadedFile('x.exe', b'MZ', content_type='application/octet-stream')
    assert as_maint.post('/api/equipment/', {**body, 'code': 'R-3', 'photo': exe}, format='multipart').status_code == 400
    assert Equipment.objects.count() == 1
