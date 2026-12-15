from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.accounts.models import ClientFeedback, TrainerSession
from apps.analytics import reports
from apps.core.utils import today
from apps.equipment.models import EquipmentUsage
from apps.maintenance.models import Complaint, MaintenanceTask
from apps.memberships.models import Payment
from apps.workouts.models import BodyMeasurement, Exercise, RecoveryRecord, WorkoutExercise, WorkoutPlan, WorkoutProgress

from .conftest import client_for, make_user
from .factories import give_membership, make_equipment, make_plan

pytestmark = pytest.mark.django_db


@pytest.fixture
def ex(db):
    return Exercise.objects.create(name='Bench Press', muscle_group='chest', equipment_type='barbell')


def log_days(client_user, ex, days_ago):
    for d in days_ago:
        WorkoutProgress.objects.create(client=client_user.client_profile, exercise=ex, logged_on=today() - timedelta(days=d), sets_done=3, reps_done=10)


# ---------------------------------------------------------------- access control

@pytest.mark.parametrize('url,allowed', [
    ('/api/analytics/client/', {'client'}), ('/api/analytics/trainer/', {'trainer'}),
    ('/api/analytics/maintenance/', {'maintenance', 'admin'}), ('/api/analytics/admin/', {'admin'}),
    ('/api/analytics/workflow/', {'maintenance', 'admin'}), ('/api/analytics/insights/', {'trainer', 'maintenance', 'admin'}),
    ('/api/reports/', {'maintenance', 'admin'}),
])
def test_analytics_role_matrix(url, allowed, as_client, as_trainer, as_maint, as_admin, anon):
    assert anon.get(url).status_code == 401
    for role, c in {'client': as_client, 'trainer': as_trainer, 'maintenance': as_maint, 'admin': as_admin}.items():
        r = c.get(url)
        assert r.status_code == (200 if role in allowed else 403), (url, role, r.status_code, getattr(r, 'data', ''))


# ---------------------------------------------------------------- client

def test_client_dashboard_uses_real_logs(as_client, client_user, ex):
    r = as_client.get('/api/analytics/client/')
    assert r.status_code == 200 and r.data['streak_days'] == 0 and r.data['adherence_pct'] is None and r.data['membership']['state'] == 'none'
    log_days(client_user, ex, [0, 1, 2, 5])
    BodyMeasurement.objects.create(client=client_user.client_profile, measured_on=today() - timedelta(days=20), weight_kg=Decimal('80.0'))
    BodyMeasurement.objects.create(client=client_user.client_profile, measured_on=today(), weight_kg=Decimal('78.5'))
    RecoveryRecord.objects.create(client=client_user.client_profile, recorded_on=today(), sleep_hours=Decimal('7.0'), soreness=2, fatigue=3)
    give_membership(client_user)
    r = as_client.get('/api/analytics/client/').data
    assert r['streak_days'] == 3 and r['active_days_30'] == 4
    assert r['weight_change_kg'] == -1.5 and r['recovery_14d']['avg_sleep_hours'] == 7.0
    assert r['muscle_balance'][0]['exercise__muscle_group'] == 'chest' and r['muscle_balance'][0]['count'] == 4
    assert r['membership']['state'] in ('active', 'expiring') and sum(w['days_trained'] for w in r['weekly_sessions']) >= 3


def test_client_adherence_from_active_plan(as_client, client_user, ex):
    plan = WorkoutPlan.objects.create(client=client_user.client_profile, title='P', status='active')
    for day in (1, 3):
        WorkoutExercise.objects.create(plan=plan, exercise=ex, day=day)
    log_days(client_user, ex, [0, 2])  # 2 distinct days logged against 2/week * 4 weeks
    assert as_client.get('/api/analytics/client/').data['adherence_pct'] == 25


def test_clients_see_only_their_own_numbers(as_client, other_client_user, client_user, ex):
    log_days(other_client_user, ex, [0, 1, 2, 3, 4])
    assert as_client.get('/api/analytics/client/').data['active_days_30'] == 0


# ---------------------------------------------------------------- trainer

def test_trainer_dashboard_only_covers_assigned_clients(as_trainer, client_user, other_client_user, trainer_user, ex):
    log_days(client_user, ex, [0, 1])
    log_days(other_client_user, ex, [0, 1, 2])
    ClientFeedback.objects.create(client=client_user.client_profile, trainer=trainer_user.trainer_profile, rating=4)
    ClientFeedback.objects.create(client=client_user.client_profile, trainer=trainer_user.trainer_profile, rating=5)
    now = timezone.now()
    TrainerSession.objects.create(trainer=trainer_user.trainer_profile, client=client_user.client_profile, starts_at=now + timedelta(days=1), ends_at=now + timedelta(days=1, hours=1))
    r = as_trainer.get('/api/analytics/trainer/').data
    assert r['clients_total'] == 1 and [c['name'] for c in r['clients']] == ['Chitra Client']
    assert r['rating_average'] == 4.5 and r['rating_count'] == 2 and r['sessions_upcoming_7d'] == 1
    assert r['clients'][0]['days_since_last_workout'] == 0 and r['clients_inactive_7d'] == 0


def test_trainer_sees_weight_only_with_consent(as_trainer, client_user):
    BodyMeasurement.objects.create(client=client_user.client_profile, measured_on=today() - timedelta(days=9), weight_kg=Decimal('70'))
    BodyMeasurement.objects.create(client=client_user.client_profile, measured_on=today(), weight_kg=Decimal('72'))
    assert 'weight_change_kg' not in as_trainer.get('/api/analytics/trainer/').data['clients'][0]
    client_user.client_profile.share_measurements = True
    client_user.client_profile.save()
    assert as_trainer.get('/api/analytics/trainer/').data['clients'][0]['weight_change_kg'] == 2.0


# ---------------------------------------------------------------- maintenance and admin

def test_maintenance_dashboard_counts_real_records(as_maint, maint_user, client_user):
    tm, bike = make_equipment(), make_equipment(code='BK-01', name='Bike 1', etype='bike')
    for _ in range(2):
        Complaint.objects.create(equipment=tm, reporter=client_user, reporter_role='client', description='Belt slipping')
    MaintenanceTask.objects.create(equipment=tm, title='Fix belt', priority='high', status='open', due_date=today() - timedelta(days=2))
    MaintenanceTask.objects.create(equipment=bike, title='Oil', priority='low', status='completed', started_at=timezone.now() - timedelta(hours=5), completed_at=timezone.now(), actual_cost=Decimal('300'))
    r = as_maint.get('/api/analytics/maintenance/').data
    assert r['tasks_overdue'] == 1 and r['repairs_completed_90d'] == 1 and r['avg_repair_hours_90d'] == 5.0
    assert r['tasks_by_status'] == {'open': 1, 'completed': 1} and r['repair_cost_90d'] == '300.00'
    assert sum(w['count'] for w in r['complaints_per_week']) == 2
    assert {s['status']: s['count'] for s in r['equipment_by_status']} == {'operational': 2}


def test_downtime_is_rebuilt_from_status_history(as_maint, maint_user):
    from apps.analytics.services import downtime_hours
    from apps.equipment.models import EquipmentStatusHistory
    from apps.equipment.services import change_status
    tm = make_equipment()
    change_status(tm, 'under_repair', maint_user, reason='belt')
    EquipmentStatusHistory.objects.filter(equipment=tm).update(changed_at=timezone.now() - timedelta(hours=10))
    assert 9.9 <= downtime_hours(timezone.now() - timedelta(days=30)) <= 10.2
    change_status(tm, 'operational', maint_user, reason='fixed')
    assert 9.9 <= downtime_hours(timezone.now() - timedelta(days=30)) <= 10.2   # stops counting once back in service


def test_admin_dashboard_revenue_and_members(as_admin, client_user, other_client_user):
    plan = make_plan()
    for c, amt in ((client_user, '1500.00'), (other_client_user, '1000.00')):
        Payment.objects.create(client=c.client_profile, plan=plan, original_amount=amt, amount=amt, status='paid', gateway='manual', paid_at=timezone.now(), receipt_no=f'R-{c.pk}')
        give_membership(c, plan)
    Payment.objects.create(client=client_user.client_profile, plan=plan, original_amount='500', amount='500', status='failed', gateway='mock')
    r = as_admin.get('/api/analytics/admin/').data
    assert r['revenue_this_month'] == 2500.0 and r['memberships_active'] == 2 and r['members_total'] == 2
    assert r['revenue_by_month'][-1]['revenue'] == 2500.0 and len(r['revenue_by_month']) == 6
    assert r['plan_distribution'] == [{'plan': 'Monthly', 'active': 2}]


def test_admin_usage_and_availability(as_admin):
    tm = make_equipment()
    make_equipment(code='BK-01', name='Bike', etype='bike', status='under_repair')
    EquipmentUsage.objects.create(equipment=tm, used_on=today(), minutes=45)
    r = as_admin.get('/api/analytics/admin/').data
    assert r['most_used_30d'][0]['code'] == 'TM-01' and r['most_used_30d'][0]['minutes'] == 45
    assert r['equipment_availability'] == {'available': 1, 'unavailable': 1}


# ---------------------------------------------------------------- insights and workflow

def test_insights_flag_repeat_complaints_and_stay_labelled_as_observations(as_maint, client_user):
    tm = make_equipment()
    for _ in range(3):
        Complaint.objects.create(equipment=tm, reporter=client_user, reporter_role='client', description='Noise')
    r = as_maint.get('/api/analytics/insights/').data
    assert any('3 complaints' in i['title'] for i in r['insights']) and 'not AI predictions' in r['note']


def test_insights_for_trainer_are_scoped(as_trainer, client_user, other_client_user):
    r = as_trainer.get('/api/analytics/insights/').data['insights']
    assert len(r) == 1 and '1 client' in r[0]['title'] and 'Chitra' in r[0]['detail'] and 'Other Client' not in r[0]['detail']


def test_workflow_monitor_lists_stuck_items(as_admin, client_user):
    tm = make_equipment()
    t = MaintenanceTask.objects.create(equipment=tm, title='Old task', status='open')
    MaintenanceTask.objects.filter(pk=t.pk).update(created_at=timezone.now() - timedelta(hours=60))
    r = as_admin.get('/api/analytics/workflow/').data
    assert {s['key']: s['count'] for s in r['stages']}['tasks_open'] == 1
    assert r['stuck'][0]['kind'] == 'task' and r['stuck'][0]['age_hours'] >= 59


# ---------------------------------------------------------------- reports

def test_csv_neutralises_formula_injection():
    assert reports.safe('=HYPERLINK("http://evil")') == "'=HYPERLINK(\"http://evil\")"
    for bad in ('+1+1', '-2', '@SUM(A1)', '\tcmd'):
        assert reports.safe(bad).startswith("'")
    assert reports.safe('Normal') == 'Normal' and reports.safe(None) == '' and reports.safe(0) == '0'


def test_report_export_permissions_and_content(as_admin, as_maint, as_client, as_trainer, client_user):
    make_equipment(name='=cmd|calc')
    r = as_admin.get('/api/reports/equipment/')
    assert r.status_code == 200 and r['Content-Type'].startswith('text/csv') and 'attachment' in r['Content-Disposition']
    body = r.content.decode()
    assert body.splitlines()[0].startswith('Code,Name') and "'=cmd|calc" in body and ',=cmd' not in body
    assert as_maint.get('/api/reports/equipment/').status_code == 200
    assert as_maint.get('/api/reports/payments/').status_code == 403 and as_maint.get('/api/reports/users/').status_code == 403
    assert as_client.get('/api/reports/equipment/').status_code == 403 and as_trainer.get('/api/reports/equipment/').status_code == 403
    assert as_admin.get('/api/reports/nope/').status_code == 404
    assert [x['name'] for x in as_maint.get('/api/reports/').data] == ['equipment', 'usage', 'complaints', 'maintenance-tasks', 'risk']


def test_report_date_range_and_validation(as_admin, client_user):
    plan = make_plan()
    old = Payment.objects.create(client=client_user.client_profile, plan=plan, original_amount=100, amount=100, status='paid', gateway='manual', receipt_no='OLD-1', paid_at=timezone.now())
    Payment.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=60))
    Payment.objects.create(client=client_user.client_profile, plan=plan, original_amount=200, amount=200, status='paid', gateway='manual', receipt_no='NEW-1', paid_at=timezone.now())
    start = (today() - timedelta(days=7)).isoformat()
    body = as_admin.get(f'/api/reports/payments/?from={start}').content.decode()
    assert 'NEW-1' in body and 'OLD-1' not in body
    assert 'OLD-1' in as_admin.get('/api/reports/payments/').content.decode()
    r = as_admin.get('/api/reports/payments/?from=yesterday')
    assert r.status_code == 400 and 'from' in r.data['detail']


def test_report_export_is_audited(as_admin, admin_user):
    from apps.audit.models import AuditLog
    as_admin.get('/api/reports/users/')
    assert AuditLog.objects.filter(action='report.exported', actor=admin_user).exists()


# ---------------------------------------------------------------- both databases (run.bat uses SQLite, servers use PostgreSQL)

def test_latest_risk_per_machine_gives_one_newest_row_each_and_works_on_sqlite_and_postgres():
    from apps.maintenance.models import MaintenanceRiskAssessment as R
    a, b = make_equipment(code='RK-1'), make_equipment(code='RK-2', name='Second')
    R.objects.create(equipment=a, score=10, level='low')
    newest_a = R.objects.create(equipment=a, score=80, level='high')
    only_b = R.objects.create(equipment=b, score=40, level='medium')
    rows = list(R.objects.latest_per_machine())
    assert [r.pk for r in rows] == [newest_a.pk, only_b.pk]


def test_dashboards_and_reports_that_read_latest_risk_answer_200(as_maint, as_admin, maint_user):
    from apps.maintenance.models import MaintenanceRiskAssessment as R
    eq = make_equipment(code='RK-3')
    R.objects.create(equipment=eq, score=85, level='high', factors=[{'name': 'Age', 'points': 20, 'detail': ''}])
    d = as_maint.get('/api/analytics/maintenance/')
    assert d.status_code == 200 and d.data['risk_top'][0]['code'] == 'RK-3'
    assert as_admin.get('/api/analytics/admin/').status_code == 200
    assert as_admin.get('/api/analytics/insights/').status_code == 200
