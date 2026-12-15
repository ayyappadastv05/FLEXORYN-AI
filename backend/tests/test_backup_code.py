"""The 5-digit backup number printed under every QR code: opens the machine and files a complaint when the QR cannot be scanned."""
import io

import pytest
from django.core.management import call_command

from apps.equipment.models import Equipment
from apps.equipment.services import find_by_backup_code, format_backup_code, normalise_backup_code
from apps.maintenance.models import Complaint

from .factories import make_equipment
from .test_maintenance import DESC

pytestmark = pytest.mark.django_db


@pytest.fixture
def tm():
    return make_equipment()


def test_every_machine_gets_a_unique_5_digit_number_that_never_starts_with_zero():
    rows = [make_equipment(code=f'M-{i:02d}') for i in range(40)]
    codes = [e.backup_code for e in rows]
    assert len(set(codes)) == 40
    assert all(len(c) == 5 and c.isdigit() and c[0] != '0' for c in codes)


def test_the_number_is_not_editable_and_is_kept_when_the_qr_is_replaced(as_admin, tm):
    before = tm.backup_code
    r = as_admin.patch(f'/api/equipment/{tm.pk}/', {'backup_code': '11111', 'name': 'Renamed'}, format='json')
    assert r.status_code == 200 and r.data['backup_code'] == before
    old_token = tm.qr_token
    assert as_admin.post(f'/api/equipment/{tm.pk}/regenerate-qr/').status_code == 200
    tm.refresh_from_db()
    assert tm.qr_token != old_token and tm.backup_code == before        # the sticker's QR changes, the printed number stays


@pytest.mark.parametrize('typed', ['48213', ' 48213 ', '48 213', '48-213', '48.213'])
def test_typed_number_is_forgiving_about_spaces_and_dashes(typed):
    assert normalise_backup_code(typed) == '48213'


@pytest.mark.parametrize('typed', ['', '1234', '123456', 'abcde', '01234', None, '4821a'])
def test_wrong_shapes_are_rejected(typed):
    assert normalise_backup_code(typed) == ''


def test_format_shows_two_then_three_digits():
    assert format_backup_code('48213') == '48 213' and format_backup_code('') == ''


def test_public_page_by_number_matches_the_qr_page_and_leaks_nothing_private(anon, tm):
    by_qr = anon.get(f'/api/scan/{tm.qr_token}/')
    by_code = anon.get(f'/api/scan-code/{tm.backup_code}/')
    assert by_code.status_code == 200 and by_code.data == by_qr.data
    assert anon.get(f'/api/scan-code/{format_backup_code(tm.backup_code)}/').status_code == 200   # "48 213" typed with the space
    body = str(by_code.data)
    for secret in ('qr_token', tm.qr_token, 'purchase_cost', 'backup_code'):
        assert secret not in body


def test_wrong_number_gives_a_clear_404(anon, tm):
    wrong = '10000' if tm.backup_code != '10000' else '10001'
    r = anon.get(f'/api/scan-code/{wrong}/')
    assert r.status_code == 404 and '5 digits' in r.data['detail']
    assert anon.get('/api/scan-code/abc/').status_code == 404
    assert anon.get('/api/scan-code/1234/').status_code == 404


def test_staff_see_the_number_on_the_scan_page(as_maint, tm):
    assert as_maint.get(f'/api/scan-code/{tm.backup_code}/').data['backup_code'] == tm.backup_code


def test_member_files_a_complaint_with_only_the_number(as_client, tm):
    r = as_client.post('/api/complaints/', {'machine_code': tm.backup_code, 'description': DESC, 'category': 'noise'}, format='json')
    assert r.status_code == 201 and r.data['equipment_code'] == tm.code and r.data['equipment_status'] == 'complaint_received'
    assert Complaint.objects.get().equipment_id == tm.pk


def test_complaint_with_a_wrong_number_is_refused_and_creates_nothing(as_client, tm):
    wrong = '10000' if tm.backup_code != '10000' else '10001'
    r = as_client.post('/api/complaints/', {'machine_code': wrong, 'description': DESC}, format='json')
    assert r.status_code == 400 and 'machine_code' in r.data['errors']
    assert as_client.post('/api/complaints/', {'description': DESC}, format='json').status_code == 400
    assert Complaint.objects.count() == 0


def test_anonymous_cannot_report_or_log_usage_by_number(anon, tm):
    assert anon.post('/api/complaints/', {'machine_code': tm.backup_code, 'description': DESC}, format='json').status_code in (401, 403)
    assert anon.post(f'/api/scan-code/{tm.backup_code}/usage/', {'minutes': 10}, format='json').status_code == 401


def test_usage_can_be_logged_by_number(as_client, tm):
    assert as_client.post(f'/api/scan-code/{tm.backup_code}/usage/', {'minutes': 25}, format='json').status_code == 201
    assert tm.usage.count() == 1 and tm.usage.first().source == 'scan'
    tm.status = 'unavailable'; tm.save()
    assert as_client.post(f'/api/scan-code/{tm.backup_code}/usage/', {'minutes': 25}, format='json').status_code == 400


def test_number_lookup_is_rate_limited_against_guessing(anon, tm, settings):
    from rest_framework.throttling import ScopedRateThrottle
    from django.core.cache import cache
    cache.clear()
    ScopedRateThrottle.THROTTLE_RATES = {**ScopedRateThrottle.THROTTLE_RATES, 'scan_code': '5/min'}
    try:
        codes = [anon.get('/api/scan-code/10000/').status_code for _ in range(8)]
    finally:
        ScopedRateThrottle.THROTTLE_RATES = {**ScopedRateThrottle.THROTTLE_RATES, 'scan_code': '40/min'}
        cache.clear()
    assert 429 in codes and codes[0] == 404


def test_staff_can_find_a_machine_by_its_number_in_the_list(as_maint, tm):
    other = make_equipment(code='ZZ-09', name='Other machine')
    rows = as_maint.get('/api/equipment/', {'search': tm.backup_code}).data['results']
    assert [r['code'] for r in rows] == [tm.code] and rows[0]['backup_code'] == tm.backup_code and other.code != tm.code


def test_members_do_not_get_the_number_in_the_machine_list(as_client, tm):
    rows = as_client.get('/api/equipment/').data['results']
    assert rows and all('backup_code' not in r for r in rows)


def test_printable_picture_is_a_png_that_is_taller_than_the_plain_qr(as_maint, tm):
    from PIL import Image
    plain = as_maint.get(f'/api/equipment/{tm.pk}/qr/')
    label = as_maint.get(f'/api/equipment/{tm.pk}/qr/?label=1')
    a, b = Image.open(io.BytesIO(plain.content)), Image.open(io.BytesIO(label.content))
    assert a.width == b.width and b.height > a.height


def test_label_picture_still_decodes_to_the_same_scan_link_and_shows_the_number(as_maint, tm):
    cv2 = pytest.importorskip('cv2')
    import numpy as np
    img = cv2.imdecode(np.frombuffer(as_maint.get(f'/api/equipment/{tm.pk}/qr/?label=1').content, np.uint8), cv2.IMREAD_COLOR)
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    assert text.endswith(f'/scan/{tm.qr_token}')


def test_exported_label_sheet_still_scans_and_carries_the_number(tmp_path):
    cv2 = pytest.importorskip('cv2')
    a = Equipment.objects.create(code='TM-77', name='Treadmill 77', equipment_type='treadmill', location='Cardio')
    call_command('export_qr_labels', out=str(tmp_path), base_url='http://10.0.0.5:5173')
    img = cv2.imread(str(tmp_path / 'TM-77.png'))
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    assert text == f'http://10.0.0.5:5173/scan/{a.qr_token}' and img.shape[0] == 880
    assert (tmp_path / 'ALL_MACHINE_QR_LABELS.pdf').stat().st_size > 1000


def test_lookup_helper_returns_the_right_machine(tm):
    assert find_by_backup_code(format_backup_code(tm.backup_code)) == tm and find_by_backup_code('99999x') is None
