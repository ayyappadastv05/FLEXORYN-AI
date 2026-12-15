from datetime import timedelta

import pytest
from django.utils import timezone

from apps.equipment import downtime
from apps.equipment.models import Equipment, EquipmentDowntimeInterval, EquipmentStatusHistory
from apps.equipment.services import change_status
from apps.maintenance.models import Complaint

pytestmark = pytest.mark.django_db


@pytest.fixture
def eq(admin_user):
    return Equipment.objects.create(name='Treadmill 1', code='TM-01', equipment_type='treadmill', location='Cardio', status='operational')


def go(eq, admin, status):
    return change_status(eq, status, admin, 'test reason')


def test_interval_opens_when_machine_goes_down_and_closes_when_it_is_usable_again(eq, admin_user):
    go(eq, admin_user, 'under_repair')
    i = EquipmentDowntimeInterval.objects.get()
    assert i.ended_at is None and i.start_status == 'under_repair'
    go(eq, admin_user, 'awaiting_parts')                     # still down, same interval
    go(eq, admin_user, 'verification_pending')
    assert EquipmentDowntimeInterval.objects.count() == 1
    go(eq, admin_user, 'repaired')
    i.refresh_from_db()
    assert i.ended_at is not None and i.end_status == 'repaired' and i.hours >= 0


def test_flagged_but_usable_statuses_are_not_downtime(eq, admin_user):
    go(eq, admin_user, 'complaint_received')
    go(eq, admin_user, 'maintenance_required')
    assert not EquipmentDowntimeInterval.objects.exists()


def test_retiring_ends_downtime_and_machine_is_excluded_from_availability(eq, admin_user):
    go(eq, admin_user, 'unavailable')
    go(eq, admin_user, 'retired')
    assert EquipmentDowntimeInterval.objects.get().ended_at is not None
    assert downtime.report(30)['equipment_count'] == 0


def test_only_one_open_interval_per_machine_is_possible(eq):
    EquipmentDowntimeInterval.objects.create(equipment=eq, started_at=timezone.now(), start_status='under_repair')
    from django.db import IntegrityError, transaction
    with pytest.raises(IntegrityError), transaction.atomic():
        EquipmentDowntimeInterval.objects.create(equipment=eq, started_at=timezone.now(), start_status='unavailable')


def test_mttr_availability_and_open_downtime_are_computed_from_the_intervals(eq, admin_user):
    now = timezone.now()
    EquipmentDowntimeInterval.objects.create(equipment=eq, started_at=now - timedelta(days=10), ended_at=now - timedelta(days=10) + timedelta(hours=10), start_status='under_repair', end_status='repaired')
    EquipmentDowntimeInterval.objects.create(equipment=eq, started_at=now - timedelta(days=5), ended_at=now - timedelta(days=5) + timedelta(hours=20), start_status='under_repair', end_status='repaired')
    r = downtime.report(30)
    assert r['mttr_hours'] == 15.0 and r['repairs_completed'] == 2 and r['downtime_hours'] == 30.0 and r['longest_repair_hours'] == 20.0
    assert r['availability_percent'] == round(100 * (1 - 30 / (1 * 30 * 24)), 1)
    assert r['open_now'] == [] and r['top_downtime'][0]['events'] == 2
    go(eq, admin_user, 'under_repair')
    assert downtime.report(30)['open_now'][0]['code'] == 'TM-01'


def test_a_period_before_the_window_is_not_counted(eq):
    now = timezone.now()
    EquipmentDowntimeInterval.objects.create(equipment=eq, started_at=now - timedelta(days=200), ended_at=now - timedelta(days=190), start_status='under_repair')
    r = downtime.report(30)
    assert r['downtime_hours'] == 0 and r['mttr_hours'] is None and r['availability_percent'] == 100.0


def test_repeat_faults_need_several_separate_complaints_and_ignore_dismissed(eq, client_user):
    def c(status='open', cat='noise_vibration'):
        return Complaint.objects.create(equipment=eq, reporter=client_user, reporter_role='client', description='x' * 12, category=cat, status=status)
    c()
    assert downtime.repeat_faults() == []
    c(); c(status='dismissed')
    r = downtime.repeat_faults()
    assert len(r) == 1 and r[0]['complaints'] == 2 and 'came back' in r[0]['note']
    c(cat='display_console')
    assert downtime.repeat_faults()[0]['complaints'] == 3


def test_rebuild_recovers_intervals_from_history(eq, admin_user):
    go(eq, admin_user, 'under_repair'); go(eq, admin_user, 'repaired')
    before = [(i.started_at, i.ended_at) for i in EquipmentDowntimeInterval.objects.all()]
    EquipmentDowntimeInterval.objects.all().delete()
    downtime.rebuild(eq)
    assert [(i.started_at, i.ended_at) for i in EquipmentDowntimeInterval.objects.all()] == before


def test_endpoint_roles(as_admin, as_maint, as_client, as_trainer, eq):
    assert as_admin.get('/api/analytics/downtime/?days=30').status_code == 200
    assert as_maint.get('/api/analytics/downtime/').data['days'] == 90
    assert as_maint.get('/api/analytics/downtime/?days=5').data['days'] == 90          # out-of-range falls back
    assert as_client.get('/api/analytics/downtime/').status_code == 403
    assert as_trainer.get('/api/analytics/downtime/').status_code == 403


def test_dashboard_and_downtime_page_always_agree(as_maint, as_admin):
    """One source of truth: the dashboard's downtime tile must equal the Downtime report, not a separate calculation."""
    for who in (as_maint, as_admin):
        dash = who.get('/api/analytics/maintenance/').data
        d30 = who.get('/api/analytics/downtime/?days=30').data
        assert dash['downtime_hours_30d'] == d30['downtime_hours']
