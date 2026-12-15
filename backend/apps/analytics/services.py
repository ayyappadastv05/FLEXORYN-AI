"""Every number on every dashboard comes from a query in this file. Nothing is hard-coded or estimated."""
import statistics
from decimal import Decimal
from collections import defaultdict
from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncMonth, TruncWeek
from django.utils import timezone

from apps.accounts.models import ClientProfile, ClientFeedback, TrainerProfile, TrainerSession
from apps.audit.services import get_setting
from apps.core.utils import today
from apps.equipment.constants import STATUS_LABELS, UNAVAILABLE_STATUSES, availability
from apps.equipment.models import Equipment, EquipmentStatusHistory, EquipmentUsage
from apps.equipment.services import inspection_overdue
from apps.maintenance.models import Complaint, FaultReport, MaintenanceRiskAssessment, MaintenanceTask, SparePart
from apps.memberships.models import Membership, MembershipPlan, Offer, Payment
from apps.workouts.models import AdaptationProposal, BodyMeasurement, RecoveryRecord, WorkoutPlan, WorkoutProgress


def _weeks_back(n):
    start = today() - timedelta(days=today().weekday())
    return [start - timedelta(weeks=i) for i in range(n - 1, -1, -1)]


def _month_starts(n):
    d = today().replace(day=1)
    out = []
    for _ in range(n):
        out.append(d)
        d = (d - timedelta(days=1)).replace(day=1)
    return out[::-1]


def adherence_pct(client, weeks=4):
    plan = WorkoutPlan.objects.filter(client=client, status='active').first()
    if not plan:
        return None
    per_week = plan.items.values('day').distinct().count()
    if not per_week:
        return None
    since = today() - timedelta(days=7 * weeks - 1)
    logged = WorkoutProgress.objects.filter(client=client, logged_on__gte=since).values('logged_on').distinct().count()
    return min(100, round(100 * logged / (per_week * weeks)))


# ----------------------------------------------------------------------------------------------- client

def client_dashboard(client):
    from apps.memberships.services import membership_state
    weeks = _weeks_back(8)
    rows = WorkoutProgress.objects.filter(client=client, logged_on__gte=weeks[0])
    per_week = defaultdict(set)
    for d in rows.values_list('logged_on', flat=True):
        per_week[d - timedelta(days=d.weekday())].add(d)
    since30 = today() - timedelta(days=29)
    last30 = WorkoutProgress.objects.filter(client=client, logged_on__gte=since30)
    days = set(last30.values_list('logged_on', flat=True))
    streak, cursor = 0, today() if today() in days else today() - timedelta(days=1)
    while cursor in days:
        streak += 1
        cursor -= timedelta(days=1)
    meas = list(BodyMeasurement.objects.filter(client=client).order_by('measured_on')[:200])
    weights = [m for m in meas if m.weight_kg is not None]
    rec = RecoveryRecord.objects.filter(client=client, recorded_on__gte=today() - timedelta(days=13)).aggregate(sleep=Avg('sleep_hours'), fatigue=Avg('fatigue'), n=Count('id'))
    st = membership_state(client)
    return {
        'weekly_sessions': [{'week': w, 'days_trained': len(per_week.get(w, []))} for w in weeks],
        'active_days_30': len(days), 'streak_days': streak, 'adherence_pct': adherence_pct(client),
        'muscle_balance': list(last30.values('exercise__muscle_group').annotate(count=Count('id')).order_by('-count')),
        'weight_trend': [{'date': m.measured_on, 'weight_kg': m.weight_kg} for m in weights],
        'weight_change_kg': round(float(weights[-1].weight_kg - weights[0].weight_kg), 1) if len(weights) >= 2 else None,
        'recovery_14d': {'avg_sleep_hours': round(float(rec['sleep']), 1) if rec['sleep'] else None, 'avg_fatigue': round(float(rec['fatigue']), 1) if rec['fatigue'] else None, 'days_logged': rec['n']},
        'membership': {'state': st['state'], 'days_left': st['days_left'], 'ends': st['membership'].end_date if st['membership'] else None},
        'goal': client.get_goal_display(),
    }


# ----------------------------------------------------------------------------------------------- trainer

def trainer_dashboard(trainer):
    clients = list(ClientProfile.objects.filter(assigned_trainer=trainer).select_related('user'))
    rows, inactive = [], 0
    for c in clients:
        last = WorkoutProgress.objects.filter(client=c).order_by('-logged_on').values_list('logged_on', flat=True).first()
        days_since = (today() - last).days if last else None
        if days_since is None or days_since >= 7:
            inactive += 1
        row = {'client': c.pk, 'name': c.user.full_name, 'goal': c.get_goal_display(), 'adherence_pct': adherence_pct(c), 'days_since_last_workout': days_since,
               'has_active_plan': WorkoutPlan.objects.filter(client=c, status='active').exists()}
        if c.share_measurements:
            w = list(BodyMeasurement.objects.filter(client=c, weight_kg__isnull=False).order_by('measured_on').values_list('weight_kg', flat=True))
            row['weight_change_kg'] = round(float(w[-1] - w[0]), 1) if len(w) >= 2 else None
        rows.append(row)
    fb = ClientFeedback.objects.filter(trainer=trainer).aggregate(avg=Avg('rating'), n=Count('id'))
    now = timezone.now()
    sess = TrainerSession.objects.filter(trainer=trainer)
    adh = [r['adherence_pct'] for r in rows if r['adherence_pct'] is not None]
    return {
        'clients_total': len(clients), 'clients_with_plan': sum(1 for r in rows if r['has_active_plan']), 'clients_inactive_7d': inactive,
        'average_adherence_pct': round(statistics.mean(adh)) if adh else None, 'clients': rows,
        'rating_average': round(fb['avg'], 2) if fb['avg'] else None, 'rating_count': fb['n'],
        'sessions_upcoming_7d': sess.filter(status='scheduled', starts_at__gte=now, starts_at__lte=now + timedelta(days=7)).count(),
        'sessions_completed_30d': sess.filter(status='completed', starts_at__gte=now - timedelta(days=30)).count(),
        'pending_adaptations': AdaptationProposal.objects.filter(plan__client__assigned_trainer=trainer, status='pending').count(),
        'equipment_down': Equipment.objects.filter(status__in=UNAVAILABLE_STATUSES).exclude(status='retired').count(),
    }


# ----------------------------------------------------------------------------------------------- maintenance

def downtime_hours(since):
    """Hours machines spent in an unavailable state since `since`, rebuilt from the status history."""
    now = timezone.now()
    total = 0.0
    hist = defaultdict(list)
    for h in EquipmentStatusHistory.objects.order_by('equipment_id', 'changed_at').values('equipment_id', 'old_status', 'new_status', 'changed_at'):
        hist[h['equipment_id']].append(h)
    for eq_id, rows in hist.items():
        state, at = rows[0]['old_status'], since
        for h in rows:
            if h['changed_at'] <= since:
                state = h['new_status']
                continue
            if state in UNAVAILABLE_STATUSES:
                total += (h['changed_at'] - at).total_seconds()
            state, at = h['new_status'], h['changed_at']
        if state in UNAVAILABLE_STATUSES:
            total += (now - max(at, since)).total_seconds()
    return round(total / 3600, 1)


def maintenance_dashboard():
    weeks = _weeks_back(8)
    complaints = defaultdict(int)
    for c in Complaint.objects.filter(created_at__date__gte=weeks[0]).values_list('created_at', flat=True):
        d = c.date()
        complaints[d - timedelta(days=d.weekday())] += 1
    done = MaintenanceTask.objects.filter(status='completed', started_at__isnull=False, completed_at__gte=timezone.now() - timedelta(days=90))
    hours = [(t.completed_at - t.started_at).total_seconds() / 3600 for t in done]
    risk = []
    for r in MaintenanceRiskAssessment.objects.latest_per_machine():
        if r.equipment.status != 'retired':
            risk.append({'equipment': r.equipment_id, 'code': r.equipment.code, 'name': r.equipment.name, 'score': r.score, 'level': r.level})
    risk.sort(key=lambda r: -r['score'])
    fault_cats = defaultdict(int)
    for f in FaultReport.objects.exclude(confirmation_status='rejected').filter(created_at__gte=timezone.now() - timedelta(days=180)):
        fault_cats[f.final_category] += 1
    open_tasks = MaintenanceTask.objects.filter(status__in=MaintenanceTask.OPEN_STATES)
    from apps.equipment import downtime as dt   # one source of truth, so this dashboard and the Downtime page always agree
    d30 = dt.report(30)
    return {
        'tasks_by_status': {r['status']: r['n'] for r in MaintenanceTask.objects.values('status').annotate(n=Count('id'))},
        'open_tasks_by_priority': {r['priority']: r['n'] for r in open_tasks.values('priority').annotate(n=Count('id'))},
        'tasks_overdue': open_tasks.filter(due_date__lt=today()).count(),
        'avg_repair_hours_90d': round(statistics.mean(hours), 1) if hours else None, 'repairs_completed_90d': len(hours),
        'complaints_per_week': [{'week': w, 'count': complaints.get(w, 0)} for w in weeks],
        'faults_by_category': [{'category': c, 'count': n} for c, n in sorted(fault_cats.items(), key=lambda kv: -kv[1])],
        'equipment_by_status': [{'status': r['status'], 'label': STATUS_LABELS[r['status']], 'count': r['n']} for r in Equipment.objects.values('status').annotate(n=Count('id'))],
        'risk_top': risk[:6], 'risk_levels': {lv: sum(1 for r in risk if r['level'] == lv) for lv in ('low', 'medium', 'high')},
        'downtime_hours_30d': d30['downtime_hours'],
        'low_stock_parts': SparePart.objects.filter(quantity__lte=F('reorder_level')).count(),
        'faults_waiting_review': FaultReport.objects.filter(confirmation_status='pending').count(),
        'repair_cost_90d': f"{Decimal(done.aggregate(s=Sum('actual_cost'))['s'] or 0):.2f}",   # always 2 decimals (SQLite returns 300, PostgreSQL 300.00)
    }


# ----------------------------------------------------------------------------------------------- admin

def admin_dashboard():
    months = _month_starts(6)
    paid = Payment.objects.filter(status='paid', paid_at__date__gte=months[0])
    by_month = {m.date(): float(t or 0) for m, t in paid.annotate(m=TruncMonth('paid_at')).values('m').annotate(t=Sum('amount')).values_list('m', 't')}
    active = Membership.objects.filter(status='active', end_date__gte=today())
    month_start = today().replace(day=1)
    usage = EquipmentUsage.objects.filter(used_on__gte=today() - timedelta(days=29))
    trainers = []
    for t in TrainerProfile.objects.select_related('user'):
        fb = ClientFeedback.objects.filter(trainer=t).aggregate(avg=Avg('rating'), n=Count('id'))
        trainers.append({'trainer': t.pk, 'name': t.user.full_name, 'clients': t.clients.count(), 'rating': round(fb['avg'], 2) if fb['avg'] else None, 'ratings': fb['n']})
    eq = {availability(r['status']): 0 for r in Equipment.objects.exclude(status='retired').values('status').distinct()}
    for r in Equipment.objects.exclude(status='retired').values('status').annotate(n=Count('id')):
        eq[availability(r['status'])] = eq.get(availability(r['status']), 0) + r['n']
    revenue_month = float(Payment.objects.filter(status='paid', paid_at__date__gte=month_start).aggregate(s=Sum('amount'))['s'] or 0)
    return {
        'members_total': ClientProfile.objects.count(), 'members_new_this_month': ClientProfile.objects.filter(user__date_joined__date__gte=month_start).count(),
        'memberships_active': active.count(), 'memberships_expiring_7d': active.filter(end_date__lte=today() + timedelta(days=7)).count(),
        'revenue_this_month': revenue_month, 'refunds_30d': float(Payment.objects.filter(status='refunded', refunded_at__gte=timezone.now() - timedelta(days=30)).aggregate(s=Sum('amount'))['s'] or 0),
        'revenue_by_month': [{'month': m, 'revenue': by_month.get(m, 0.0)} for m in months],
        'plan_distribution': [{'plan': p.name, 'active': p.n} for p in MembershipPlan.objects.annotate(n=Count('memberships', filter=Q(memberships__status='active', memberships__end_date__gte=today()))).order_by('-n') if p.n],
        'offers': [{'code': o.code, 'redemptions': o.n} for o in Offer.objects.annotate(n=Count('payments', filter=Q(payments__status='paid'))).order_by('-n')[:5] if o.n],
        'usage_by_type_30d': [{'type': r['equipment__equipment_type'], 'minutes': r['m']} for r in usage.values('equipment__equipment_type').annotate(m=Sum('minutes')).order_by('-m')[:8]],
        'most_used_30d': [{'code': r['equipment__code'], 'name': r['equipment__name'], 'minutes': r['m']} for r in usage.values('equipment__code', 'equipment__name').annotate(m=Sum('minutes')).order_by('-m')[:5]],
        'equipment_availability': eq, 'trainers': trainers,
        'complaints_open': Complaint.objects.filter(status__in=['open', 'in_review']).count(),
        'tasks_open': MaintenanceTask.objects.filter(status__in=MaintenanceTask.OPEN_STATES).count(), 'approvals_waiting': MaintenanceTask.objects.filter(status='awaiting_approval').count(),
        'adaptations_pending': AdaptationProposal.objects.filter(status='pending').count(),
    }


# ----------------------------------------------------------------------------------------------- insights and workflow

def insights(role, trainer=None):
    """Plain findings computed from real records. They are observations, never predictions or AI claims."""
    out = []
    add = lambda sev, title, detail, link='': out.append({'severity': sev, 'title': title, 'detail': detail, 'link': link})
    now = timezone.now()
    if role in ('maintenance', 'admin'):
        for r in Complaint.objects.filter(created_at__gte=now - timedelta(days=30)).values('equipment__id', 'equipment__name', 'equipment__code').annotate(n=Count('id')).filter(n__gte=3):
            add('warning', f'{r["equipment__name"]} has {r["n"]} complaints in 30 days', 'Repeated complaints often point to an underlying fault. Consider a full inspection.', f'/maintenance/equipment/{r["equipment__id"]}')
        for r in MaintenanceRiskAssessment.objects.latest_per_machine():
            if r.level == 'high' and r.equipment.status != 'retired':
                add('critical', f'{r.equipment.name} has a high risk score ({r.score}/100)', 'Top factors: ' + ', '.join(f['name'] for f in r.factors[:3]) + '. Rule-based score.', f'/maintenance/equipment/{r.equipment_id}')
        overdue = MaintenanceTask.objects.filter(status__in=MaintenanceTask.OPEN_STATES, due_date__lt=today()).count()
        if overdue:
            add('warning', f'{overdue} maintenance task(s) are overdue', 'Check assignments and due dates.', '/maintenance/tasks')
        stale = FaultReport.objects.filter(confirmation_status='pending', created_at__lt=now - timedelta(hours=24)).count()
        if stale:
            add('warning', f'{stale} fault report(s) waiting more than 24 hours for review', 'Reporters are waiting for an answer.', '/maintenance/faults')
        low = SparePart.objects.filter(quantity__lte=F('reorder_level')).count()
        if low:
            add('info', f'{low} spare part(s) at or below reorder level', 'Reorder before a repair gets blocked.', '/maintenance/parts')
        due = [e.name for e in Equipment.objects.exclude(status='retired') if inspection_overdue(e)]
        if due:
            add('info', f'{len(due)} machine(s) overdue for inspection', ', '.join(due[:5]) + ('…' if len(due) > 5 else ''), '/maintenance/equipment')
        since = today() - timedelta(days=29)
        per_type = defaultdict(list)
        for r in EquipmentUsage.objects.filter(used_on__gte=since).values('equipment__id', 'equipment__name', 'equipment__equipment_type').annotate(m=Sum('minutes')):
            per_type[r['equipment__equipment_type']].append(r)
        for rows in per_type.values():
            if len(rows) >= 3:
                med = statistics.median(r['m'] for r in rows)
                for r in rows:
                    if med and r['m'] > 1.5 * med:
                        add('info', f'{r["equipment__name"]} is used {round(r["m"] / med, 1)}x more than similar machines', f'{r["m"]} minutes in 30 days. Heavier use wears parts faster.', f'/maintenance/equipment/{r["equipment__id"]}')
    if role == 'admin':
        exp = Membership.objects.filter(status='active', end_date__gte=today(), end_date__lte=today() + timedelta(days=7)).count()
        if exp:
            add('info', f'{exp} membership(s) expire within 7 days', 'Reminders were sent. A call from the front desk can help renewals.', '/admin/memberships')
        quiet = ClientProfile.objects.filter(memberships__status='active', memberships__end_date__gte=today()).exclude(progress__logged_on__gte=today() - timedelta(days=14)).distinct().count()
        if quiet:
            add('info', f'{quiet} active member(s) have logged no workout in 14 days', 'Possible drop-off. Trainers can check in.', '/admin/members')
        old = AdaptationProposal.objects.filter(status='pending', created_at__lt=now - timedelta(hours=24)).count()
        if old:
            add('warning', f'{old} workout adaptation(s) waiting more than 24 hours for a trainer', 'Clients may be training on a machine that is out of use.', '/admin/workflow')
    if role == 'trainer' and trainer is not None:
        quiet = [c.user.full_name for c in ClientProfile.objects.filter(assigned_trainer=trainer).select_related('user')
                 if not WorkoutProgress.objects.filter(client=c, logged_on__gte=today() - timedelta(days=7)).exists()]
        if quiet:
            add('info', f'{len(quiet)} client(s) have not logged a workout this week', ', '.join(quiet[:5]), '/trainer/clients')
        pend = AdaptationProposal.objects.filter(plan__client__assigned_trainer=trainer, status='pending').count()
        if pend:
            add('warning', f'{pend} plan change(s) waiting for your decision', 'A machine in a client plan is out of use.', '/trainer/adaptations')
    order = {'critical': 0, 'warning': 1, 'info': 2}
    return sorted(out, key=lambda i: order[i['severity']])


def workflow_monitor():
    """Where work currently sits along the central workflow, and what has been waiting too long."""
    now = timezone.now()
    day = timedelta(hours=48)
    stages = [
        ('complaints_open', 'Complaints waiting', Complaint.objects.filter(status='open').count()),
        ('faults_pending', 'AI suggestions awaiting staff review', FaultReport.objects.filter(confirmation_status='pending').count()),
        ('tasks_open', 'Tasks not started', MaintenanceTask.objects.filter(status__in=['open', 'assigned']).count()),
        ('tasks_in_progress', 'Repairs in progress', MaintenanceTask.objects.filter(status__in=['in_progress', 'awaiting_parts']).count()),
        ('awaiting_approval', 'Repairs awaiting admin approval', MaintenanceTask.objects.filter(status='awaiting_approval').count()),
        ('equipment_down', 'Machines out of use', Equipment.objects.filter(status__in=UNAVAILABLE_STATUSES).exclude(status='retired').count()),
        ('adaptations_pending', 'Workout adaptations awaiting a trainer', AdaptationProposal.objects.filter(status='pending').count()),
    ]
    stuck = [
        {'kind': 'fault', 'id': f.pk, 'summary': f'Fault on {f.equipment.name} unreviewed', 'age_hours': round((now - f.created_at).total_seconds() / 3600)}
        for f in FaultReport.objects.filter(confirmation_status='pending', created_at__lt=now - day).select_related('equipment')[:10]
    ] + [
        {'kind': 'task', 'id': t.pk, 'summary': f'Task "{t.title}" not started', 'age_hours': round((now - t.created_at).total_seconds() / 3600)}
        for t in MaintenanceTask.objects.filter(status__in=['open', 'assigned'], created_at__lt=now - day).select_related('equipment')[:10]
    ] + [
        {'kind': 'adaptation', 'id': a.pk, 'summary': f'Plan change for {a.plan.client.user.full_name} undecided', 'age_hours': round((now - a.created_at).total_seconds() / 3600)}
        for a in AdaptationProposal.objects.filter(status='pending', created_at__lt=now - day).select_related('plan__client__user')[:10]
    ]
    recent = AdaptationProposal.objects.filter(decided_at__gte=now - timedelta(days=7), status__in=['approved', 'modified']).count()
    return {'stages': [{'key': k, 'label': l, 'count': n} for k, l, n in stages], 'stuck': sorted(stuck, key=lambda s: -s['age_hours']),
            'plans_adapted_7d': recent, 'repairs_completed_7d': MaintenanceTask.objects.filter(status='completed', completed_at__gte=now - timedelta(days=7)).count()}
