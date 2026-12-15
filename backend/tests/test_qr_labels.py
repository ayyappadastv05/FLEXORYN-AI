
import pytest
from django.core.management import call_command

from apps.equipment.models import Equipment


@pytest.mark.django_db
def test_export_writes_a_pdf_and_labels_whose_qr_resolves_to_the_machine(tmp_path):
    cv2 = pytest.importorskip('cv2')   # optional: only needed to read the QR back
    a = Equipment.objects.create(code='TM-99', name='Treadmill 99', equipment_type='treadmill', location='Cardio zone')
    Equipment.objects.create(code='XX-01', name='Retired bike', equipment_type='bike', status='retired')
    call_command('export_qr_labels', out=str(tmp_path), base_url='http://192.168.1.10:5173/')
    assert (tmp_path / 'ALL_MACHINE_QR_LABELS.pdf').stat().st_size > 1000
    assert (tmp_path / 'TM-99.png').exists() and not (tmp_path / 'XX-01.png').exists()      # retired machines get no label
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(tmp_path / 'TM-99.png')))
    assert text == f'http://192.168.1.10:5173/scan/{a.qr_token}'
