"""Gym maintenance intelligence, honestly labelled: an explainable rule-based score, not a machine-learning prediction.

This is a transparent, weighted rule set (version rules-v1). It is NOT machine learning. Each point of the
score is traceable to a factor shown to staff. It uses only data the system really holds: age, recent usage,
complaints, confirmed faults, repair history and inspection dates. An optional model can be trained later
(see `train_risk_model`) but only reports a score after it has passed a data and accuracy gate.
"""
import statistics
from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.services import get_setting
from apps.equipment.models import Equipment
from apps.equipment.services import inspection_overdue
from apps.notifications.services import notify_roles

from .models import FaultReport, MaintenanceRiskAssessment, MaintenanceTask

MODEL_VERSION = 'rules-v1'
WEIGHTS = {'age': 15, 'usage': 15, 'complaints': 24, 'faults': 24, 'repeat': 8, 'inspection': 12, 'pending': 10, 'flagged': 10, 'no_service': 8}


def _type_usage_median(equipment, since):
    from apps.equipment.models import EquipmentUsage
    from django.db.models import Sum
    rows = (EquipmentUsage.objects.filter(equipment__equipment_type=equipment.equipment_type, used_on__gte=since)
            .values('equipment').annotate(m=Sum('minutes')))
    peers = [r['m'] for r in rows]
    return (statistics.median(peers), len(peers)) if peers else (0, 0)


def compute_factors(equipment, now=None):
    now = now or timezone.now()
    today = now.date()
    factors = []

    def add(key, points, name, detail):
        if points > 0:
            factors.append({'key': key, 'name': name, 'points': round(min(points, WEIGHTS[key]), 1), 'max': WEIGHTS[key], 'detail': detail})

    if equipment.installed_on:
        years = (today - equipment.installed_on).days / 365.25
        add('age', years * 2.5, 'Age of the machine', f'Installed {years:.1f} years ago.')

    from apps.equipment.models import EquipmentUsage
    from django.db.models import Sum
    since = today - timedelta(days=30)
    mine = EquipmentUsage.objects.filter(equipment=equipment, used_on__gte=since).aggregate(m=Sum('minutes'))['m'] or 0
    median, peers = _type_usage_median(equipment, since)
    if peers >= 3 and median > 0 and mine > 1.3 * median:
        add('usage', (mine / median - 1.3) * 15, 'Heavy use compared with similar machines', f'{mine} minutes in 30 days against a typical {int(median)} for this type.')
    elif peers < 3 and mine > 3000:
        add('usage', 8 + (mine - 3000) / 500, 'Heavy use', f'{mine} minutes recorded in the last 30 days.')

    complaints = equipment.complaints.filter(created_at__gte=now - timedelta(days=90)).count()
    add('complaints', complaints * 6, 'Complaints in the last 90 days', f'{complaints} complaint(s) reported.')

    confirmed = list(equipment.fault_reports.filter(confirmation_status__in=('confirmed', 'modified'), created_at__gte=now - timedelta(days=180)))
    pts = sum(8 + (4 if f.final_priority in ('high', 'critical') else 0) for f in confirmed)
    add('faults', pts, 'Confirmed faults in the last 180 days', f'{len(confirmed)} fault(s) confirmed by staff.')
    cats = {}
    for f in confirmed:
        cats[f.final_category] = cats.get(f.final_category, 0) + 1
    repeated = [c for c, n in cats.items() if n >= 2]
    add('repeat', 8 if repeated else 0, 'Same fault type recurring', f'Repeated: {", ".join(repeated)}.')

    if inspection_overdue(equipment):
        interval = int(get_setting('inspection_interval_days', 90))
        add('inspection', 12, 'Inspection overdue', f'No inspection in the last {interval} days.')

    pending = equipment.fault_reports.filter(confirmation_status='pending', ai_priority__in=('high', 'critical')).count()
    add('pending', 10 if pending else 0, 'High priority report not yet reviewed', f'{pending} report(s) waiting for staff.')

    if equipment.status == 'maintenance_required':
        add('flagged', 10, 'Already flagged Maintenance Required', 'Staff have marked this machine as needing maintenance.')

    last_done = (MaintenanceTask.objects.filter(equipment=equipment, status='completed').order_by('-completed_at')
                 .values_list('completed_at', flat=True).first())
    if equipment.installed_on and (today - equipment.installed_on).days > 365 and (last_done is None or (now - last_done).days > 365):
        add('no_service', 8, 'No service recorded in over a year', 'No completed maintenance task in the last 12 months.')

    return sorted(factors, key=lambda f: -f['points'])


def level_for(score):
    if score >= int(get_setting('risk_high_threshold', 65)):
        return 'high'
    if score >= int(get_setting('risk_medium_threshold', 35)):
        return 'medium'
    return 'low'


def assess_equipment(equipment, create_alerts=False, now=None):
    factors = compute_factors(equipment, now)
    score = int(round(min(sum(f['points'] for f in factors), 100)))
    level = level_for(score)
    previous = equipment.risk_assessments.first()
    changed = previous is None or previous.score != score or previous.level != level
    stale = previous is not None and (timezone.now() - previous.created_at) > timedelta(days=1)
    if changed or stale:
        assessment = MaintenanceRiskAssessment.objects.create(equipment=equipment, score=score, level=level, factors=factors, model_version=MODEL_VERSION)
    else:
        assessment = previous
    if create_alerts and level == 'high' and equipment.status != 'retired' and (previous is None or previous.level != 'high' or not equipment.tasks.filter(task_type='inspection', status__in=MaintenanceTask.OPEN_STATES).exists()):
        from .services import create_risk_inspection_task
        task = create_risk_inspection_task(equipment, assessment)
        if task:
            notify_roles([Role.MAINTENANCE, Role.ADMIN], f'High risk: {equipment.name}', f'Risk score {score}/100. An inspection task was created. Top factor: {factors[0]["name"] if factors else "n/a"}.',
                         'risk', f'/maintenance/equipment/{equipment.pk}', dedupe_key=f'risk-high-{equipment.pk}-{timezone.localdate()}')
    return assessment


def assess_all(create_alerts=False):
    return [assess_equipment(e, create_alerts) for e in Equipment.objects.exclude(status='retired')]
