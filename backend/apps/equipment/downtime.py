"""Downtime intervals, mean time to repair, availability and repeat faults.

Downtime means the machine was in an UNAVAILABLE status (inspection, repair, waiting for parts, verification pending, unavailable). A machine
that is only flagged "Maintenance Required" or "Complaint Received" is still usable and does not count. Retiring a machine ends its downtime:
a machine taken out of the gym for good is not "being repaired".
These are measured figures from recorded status changes. They are not predictions.
"""
from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from .constants import RETIRED, STATUS_LABELS, UNAVAILABLE_STATUSES
from .models import Equipment, EquipmentDowntimeInterval, EquipmentStatusHistory

REPEAT_WINDOW_DAYS = 90
REPEAT_MIN = 2


def track(equipment, old, new, when, reason=''):
    """Called from change_status inside its transaction."""
    open_ = EquipmentDowntimeInterval.objects.filter(equipment=equipment, ended_at__isnull=True).first()
    down = new in UNAVAILABLE_STATUSES and new != RETIRED
    if down and not open_:
        EquipmentDowntimeInterval.objects.create(equipment=equipment, started_at=when, start_status=new, reason=reason[:300])
    elif not down and open_:
        open_.ended_at, open_.end_status = max(when, open_.started_at), new
        open_.save(update_fields=['ended_at', 'end_status'])


def rebuild(equipment):
    """Recompute one machine's intervals from its status history. Used for the backfill and after history is corrected."""
    EquipmentDowntimeInterval.objects.filter(equipment=equipment).delete()
    rows = list(EquipmentStatusHistory.objects.filter(equipment=equipment).order_by('changed_at', 'id'))
    if rows and rows[0].old_status in UNAVAILABLE_STATUSES and rows[0].old_status != RETIRED:
        EquipmentDowntimeInterval.objects.create(equipment=equipment, started_at=equipment.created_at, start_status=rows[0].old_status)
    for h in rows:
        track(equipment, h.old_status, h.new_status, h.changed_at, h.reason)
    if not rows and equipment.status in UNAVAILABLE_STATUSES and equipment.status != RETIRED:
        EquipmentDowntimeInterval.objects.create(equipment=equipment, started_at=equipment.status_changed_at or equipment.created_at, start_status=equipment.status)


def _clip(i, start, end):
    a, b = max(i.started_at, start), min(i.ended_at or end, end)
    return max(0.0, (b - a).total_seconds() / 3600)


def report(days=90):
    now = timezone.now()
    start = now - timedelta(days=days)
    eqs = list(Equipment.objects.exclude(status=RETIRED))
    ivs = list(EquipmentDowntimeInterval.objects.filter(Q(ended_at__isnull=True) | Q(ended_at__gte=start)).select_related('equipment'))
    per = defaultdict(lambda: {'hours': 0.0, 'events': 0})
    for i in ivs:
        h = _clip(i, start, now)
        if h > 0:
            per[i.equipment_id]['hours'] += h
            per[i.equipment_id]['events'] += 1
    total = sum(v['hours'] for v in per.values())
    capacity = max(len(eqs), 1) * days * 24
    # Mean time to repair: closed periods that ended in the window, start to finish (whole interval, not clipped).
    done = [(i.ended_at - i.started_at).total_seconds() / 3600 for i in ivs if i.ended_at and i.ended_at >= start]
    open_now = [{'equipment_id': i.equipment_id, 'name': i.equipment.name, 'code': i.equipment.code, 'status': STATUS_LABELS.get(i.equipment.status, i.equipment.status),
                 'since': i.started_at, 'hours': round((now - i.started_at).total_seconds() / 3600, 1)} for i in ivs if i.ended_at is None]
    names = {e.pk: e for e in eqs}
    worst = sorted(([{'equipment_id': k, 'name': names[k].name, 'code': names[k].code, 'hours': round(v['hours'], 1), 'events': v['events']} for k, v in per.items() if k in names]),
                   key=lambda r: -r['hours'])[:8]
    return {'days': days, 'equipment_count': len(eqs), 'downtime_hours': round(total, 1), 'availability_percent': round(100 * (1 - total / capacity), 1),
            'downtime_events': sum(v['events'] for v in per.values()), 'repairs_completed': len(done),
            'mttr_hours': round(sum(done) / len(done), 1) if done else None, 'longest_repair_hours': round(max(done), 1) if done else None,
            'open_now': sorted(open_now, key=lambda r: -r['hours']), 'top_downtime': worst, 'repeat_faults': repeat_faults(),
            'method': 'Measured from recorded status changes. A machine counts as down while it is under inspection, under repair, waiting for parts, awaiting verification or unavailable. Nothing here is a prediction.'}


def repeat_faults(days=REPEAT_WINDOW_DAYS, minimum=REPEAT_MIN):
    """Machines with several separate complaints in the window. A rule on counts, shown so staff can look closer, not a forecast."""
    from apps.maintenance.models import Complaint
    since = timezone.now() - timedelta(days=days)
    rows = (Complaint.objects.filter(created_at__gte=since).exclude(status='dismissed').values('equipment_id', 'equipment__name', 'equipment__code')
            .annotate(n=Count('id')).filter(n__gte=minimum).order_by('-n'))
    out = []
    for r in rows:
        cats = list(Complaint.objects.filter(equipment_id=r['equipment_id'], created_at__gte=since).exclude(status='dismissed').values_list('category', flat=True))
        same = max(cats.count(c) for c in set(cats))
        out.append({'equipment_id': r['equipment_id'], 'name': r['equipment__name'], 'code': r['equipment__code'], 'complaints': r['n'], 'window_days': days, 'same_category_max': same,
                    'note': 'The same kind of problem came back.' if same >= 2 else 'Different problems on the same machine.'})
    return out
