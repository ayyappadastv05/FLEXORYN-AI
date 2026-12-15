import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import Role, User
from apps.equipment.models import Equipment
from apps.maintenance.models import FaultReport, MaintenanceRiskAssessment, MaintenanceTask
from apps.workouts.models import AdaptationProposal

from .conftest import client_for

pytestmark = pytest.mark.django_db(transaction=True)


def test_seed_builds_a_coherent_gym_and_every_dashboard_loads(settings):
    settings.DEBUG = True
    call_command('seed_demo', '--reset', verbosity=0)
    assert {r: User.objects.filter(role=r).count() for r in Role.values} == {'client': 10, 'trainer': 2, 'maintenance': 2, 'admin': 1}
    assert Equipment.objects.count() >= 25 and all(e.qr_token for e in Equipment.objects.all())
    # states a demo needs to be able to show
    assert MaintenanceTask.objects.filter(status='awaiting_approval').count() == 1 and MaintenanceTask.objects.filter(status='in_progress').count() == 1
    assert FaultReport.objects.filter(confirmation_status='pending').exists()
    assert AdaptationProposal.objects.filter(status='pending').count() >= 3
    assert MaintenanceRiskAssessment.objects.filter(level='high').exists()
    # machines finished through the workflow are really back in service
    assert Equipment.objects.get(code='TM-01').status == 'repaired' and Equipment.objects.get(code='LP-01').status == 'under_repair'
    # and one repair is waiting for its separate safety check, with the machine held out of service
    assert Equipment.objects.get(code='CB-01').status == 'verification_pending' and MaintenanceTask.objects.filter(status='awaiting_verification').count() == 1
    # every role's dashboard endpoints answer from this data
    for email, urls in {'admin@fitnexa.demo': ['/api/analytics/admin/', '/api/analytics/maintenance/', '/api/analytics/workflow/', '/api/analytics/insights/'],
                        'ravi.trainer@fitnexa.demo': ['/api/analytics/trainer/', '/api/analytics/insights/'],
                        'suresh.tech@fitnexa.demo': ['/api/analytics/maintenance/', '/api/analytics/workflow/'],
                        'arjun@fitnexa.demo': ['/api/analytics/client/']}.items():
        c = client_for(User.objects.get(email=email))
        for url in urls:
            r = c.get(url)
            assert r.status_code == 200, (email, url, r.status_code, getattr(r, 'data', ''))
    admin = client_for(User.objects.get(email='admin@fitnexa.demo')).get('/api/analytics/admin/').data
    # the seed back-dates payments to earlier days, so on the first day of a month there is honestly no revenue in that month yet
    from apps.core.utils import today
    assert admin['memberships_active'] >= 5 and (admin['revenue_this_month'] > 0 or today().day <= 1) and admin['approvals_waiting'] == 1


def test_seed_is_idempotent_and_refuses_outside_debug(settings):
    settings.DEBUG = True
    call_command('seed_demo', '--reset', verbosity=0)
    n = User.objects.count()
    call_command('seed_demo', verbosity=0)
    assert User.objects.count() == n
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command('seed_demo', '--reset', verbosity=0)
