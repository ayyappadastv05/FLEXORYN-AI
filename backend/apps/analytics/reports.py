"""CSV exports. Cells that start with a formula character are neutralised so a spreadsheet cannot run attacker-written formulas."""
import csv
import io
from datetime import datetime

from django.utils import timezone

from apps.accounts.models import User
from apps.equipment.models import Equipment, EquipmentUsage
from apps.maintenance.models import Complaint, MaintenanceRiskAssessment, MaintenanceTask
from apps.memberships.models import Membership, Payment

DANGEROUS = ('=', '+', '-', '@', '\t', '\r')


def safe(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        value = timezone.localtime(value).strftime('%Y-%m-%d %H:%M') if timezone.is_aware(value) else value.strftime('%Y-%m-%d %H:%M')
    text = str(value)
    return "'" + text if text.startswith(DANGEROUS) else text


def _range(qs, field, start, end):
    if start:
        qs = qs.filter(**{f'{field}__gte': start})
    if end:
        qs = qs.filter(**{f'{field}__lte': end})
    return qs


def _users(start, end):
    qs = _range(User.objects.all(), 'date_joined__date', start, end)
    return ['Name', 'Email', 'Role', 'Active', 'Joined'], [(u.full_name, u.email, u.role, u.is_active, u.date_joined) for u in qs]


def _payments(start, end):
    qs = _range(Payment.objects.select_related('client__user', 'plan', 'offer'), 'created_at__date', start, end)
    return (['Receipt', 'Client', 'Plan', 'Offer', 'Original', 'Discount', 'Paid', 'Status', 'Gateway', 'Paid at'],
            [(p.receipt_no, p.client.user.full_name, p.plan.name, p.offer.code if p.offer else '', p.original_amount, p.discount_amount, p.amount, p.status, p.gateway, p.paid_at) for p in qs])


def _memberships(start, end):
    qs = _range(Membership.objects.select_related('client__user', 'plan'), 'start_date', start, end)
    return ['Client', 'Plan', 'Start', 'End', 'Status'], [(m.client.user.full_name, m.plan.name, m.start_date, m.end_date, m.effective_status) for m in qs]


def _equipment(start, end):
    return (['Code', 'Name', 'Type', 'Brand', 'Location', 'Status', 'Installed'],
            [(e.code, e.name, e.get_equipment_type_display(), e.brand, e.location, e.get_status_display(), e.installed_on) for e in Equipment.objects.all()])


def _usage(start, end):
    qs = _range(EquipmentUsage.objects.select_related('equipment'), 'used_on', start, end)
    return ['Date', 'Machine', 'Code', 'Minutes', 'Sessions', 'Source'], [(u.used_on, u.equipment.name, u.equipment.code, u.minutes, u.sessions, u.source) for u in qs]


def _complaints(start, end):
    qs = _range(Complaint.objects.select_related('equipment', 'reporter'), 'created_at__date', start, end)
    return ['Date', 'Machine', 'Reporter role', 'Description', 'Status'], [(c.created_at, c.equipment.name, c.reporter_role, c.description, c.status) for c in qs]


def _tasks(start, end):
    qs = _range(MaintenanceTask.objects.select_related('equipment', 'assigned_to__user'), 'created_at__date', start, end)
    return (['Created', 'Machine', 'Title', 'Type', 'Priority', 'Status', 'Assigned to', 'Cost', 'Completed'],
            [(t.created_at, t.equipment.name, t.title, t.task_type, t.priority, t.status, t.assigned_to.user.full_name if t.assigned_to else '', t.actual_cost, t.completed_at) for t in qs])


def _risk(start, end):
    qs = MaintenanceRiskAssessment.objects.latest_per_machine()
    return ['Code', 'Machine', 'Score', 'Level', 'Top factors', 'Method'], [(r.equipment.code, r.equipment.name, r.score, r.level, '; '.join(f['name'] for f in r.factors[:3]), r.model_version) for r in qs]


REPORTS = {
    'users': (_users, {'admin'}), 'payments': (_payments, {'admin'}), 'memberships': (_memberships, {'admin'}), 'equipment': (_equipment, {'admin', 'maintenance'}),
    'usage': (_usage, {'admin', 'maintenance'}), 'complaints': (_complaints, {'admin', 'maintenance'}), 'maintenance-tasks': (_tasks, {'admin', 'maintenance'}),
    'risk': (_risk, {'admin', 'maintenance'}),
}


def build_csv(name, start=None, end=None):
    header, rows = REPORTS[name][0](start, end)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for row in rows:
        w.writerow([safe(v) for v in row])
    return buf.getvalue()
