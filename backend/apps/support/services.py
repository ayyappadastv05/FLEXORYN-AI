from datetime import timedelta

from django.db import transaction
from django.db.models import Avg, Count, F, Q
from django.utils import timezone

from apps.accounts.models import Role
from apps.core.exceptions import ServiceError
from apps.notifications.services import notify

from .models import DUE_HOURS, SupportTicket, TicketEvent, TicketMessage

MAX_OPEN_PER_MEMBER = 5
REOPEN_DAYS = 7
# Where a status may go next. Resolving needs a note; waiting and in-progress are the handler's to set.
TRANSITIONS = {
    'open': {'assigned', 'in_progress', 'resolved'}, 'assigned': {'in_progress', 'waiting_member', 'resolved'},
    'in_progress': {'waiting_member', 'resolved'}, 'waiting_member': {'in_progress', 'resolved'},
    'resolved': {'closed', 'in_progress'}, 'closed': set(),
}
OPEN_STATES = ('open', 'assigned', 'in_progress', 'waiting_member')


def link_for(user, ticket):
    return f'/{user.role}/support/{ticket.pk}'


def is_handler(user, t):
    return user.role == Role.ADMIN or (user.role == Role.TRAINER and t.owner_id == user.pk)


def can_view(user, t):
    return t.requester_id == user.pk or is_handler(user, t)


def _event(t, actor, kind, frm='', to='', note=''):
    return TicketEvent.objects.create(ticket=t, actor=actor, kind=kind, from_status=frm, to_status=to, note=note[:300])


def _set_due(t):
    t.due_at = (t.created_at or timezone.now()) + timedelta(hours=DUE_HOURS[t.priority])


@transaction.atomic
def create_ticket(user, category, subject, description):
    if user.role != Role.CLIENT:
        raise ServiceError('Only members raise support tickets. Staff handle them.', 403)
    if SupportTicket.objects.filter(requester=user, status__in=OPEN_STATES).count() >= MAX_OPEN_PER_MEMBER:
        raise ServiceError(f'You already have {MAX_OPEN_PER_MEMBER} open tickets. Please wait for a reply or close one first.', 409)
    if SupportTicket.objects.filter(requester=user, category=category, subject__iexact=subject.strip(), status__in=OPEN_STATES).exists():
        raise ServiceError('You already have an open ticket with this subject. Add your message to that one instead.', 409)
    t = SupportTicket.objects.create(requester=user, category=category, subject=subject.strip(), description=description.strip())
    _set_due(t)
    owner = None
    if category == 'trainer_support':                      # goes straight to the assigned trainer
        cp = getattr(user, 'client_profile', None)
        if cp and cp.assigned_trainer:
            owner = cp.assigned_trainer.user
    if owner:
        t.owner, t.status = owner, 'assigned'
    t.save()
    _event(t, user, 'created', '', t.status, f'Category: {t.get_category_display()}')
    if owner:
        _event(t, user, 'assigned', 'open', 'assigned', f'Routed to {owner.full_name}')
        notify(owner, f'Support ticket {t.ticket_number}', f'{user.full_name}: {t.subject}', 'support', link_for(owner, t), f'support:new:{t.pk}')
    else:
        from apps.notifications.services import notify_role
        notify_role(Role.ADMIN, f'New support ticket {t.ticket_number}', f'{user.full_name}: {t.subject}', 'support', f'/admin/support/{t.pk}', f'support:new:{t.pk}')
    notify(user, f'We received {t.ticket_number}', 'We will reply here. You can add more details at any time.', 'support', link_for(user, t))
    return t


@transaction.atomic
def add_message(user, t, body, internal=False):
    if not can_view(user, t):
        raise ServiceError('You cannot reply to this ticket.', 403)
    body = (body or '').strip()
    if not body:
        raise ServiceError('Write a message first.')
    handler = is_handler(user, t)
    if internal and not handler:
        raise ServiceError('Only staff can add internal notes.', 403)
    if t.status == 'closed':
        raise ServiceError('This ticket is closed. Open a new ticket if you need more help.', 409)
    m = TicketMessage.objects.create(ticket=t, author=user, body=body, is_internal=internal)
    if handler and not internal:
        if not t.first_response_at:
            t.first_response_at = timezone.now()
        notify(t.requester, f'Reply on {t.ticket_number}', body[:140], 'support', link_for(t.requester, t))
    elif not handler:
        if t.status == 'resolved':
            if t.resolved_at and timezone.now() - t.resolved_at > timedelta(days=REOPEN_DAYS):
                raise ServiceError(f'This ticket was resolved more than {REOPEN_DAYS} days ago. Please open a new one.', 409)
            _move(t, user, 'in_progress', 'Reopened by the member')
        elif t.status == 'waiting_member':
            _move(t, user, 'in_progress', 'Member replied')
        if t.owner:
            notify(t.owner, f'Member replied on {t.ticket_number}', body[:140], 'support', link_for(t.owner, t))
    t.save()
    return m


def _move(t, actor, to, note=''):
    frm = t.status
    t.status = to
    if to == 'resolved':
        t.resolved_at = timezone.now()
    if to == 'closed':
        t.closed_at = timezone.now()
    if frm == 'resolved' and to == 'in_progress':
        t.resolved_at = None
    _event(t, actor, 'status', frm, to, note)


@transaction.atomic
def change_status(user, t, to, note=''):
    if not is_handler(user, t):
        raise ServiceError('Only the ticket owner or an administrator can change its status.', 403)
    if to == t.status:
        return t
    if to not in TRANSITIONS.get(t.status, set()):
        raise ServiceError(f'A {t.get_status_display().lower()} ticket cannot move to "{dict(SupportTicket._meta.get_field("status").choices).get(to, to)}".', 409)
    if to == 'assigned':
        raise ServiceError('Use assign to give the ticket an owner.')
    if to == 'resolved':
        if not (note or '').strip():
            raise ServiceError('Say what was done before you resolve the ticket.')
        t.resolution_note = note.strip()
    if not t.owner and user.role == Role.ADMIN and to == 'in_progress':
        t.owner = user                                      # whoever starts work owns it
    _move(t, user, to, note)
    if not t.first_response_at:
        t.first_response_at = timezone.now()
    t.save()
    label = dict(SupportTicket._meta.get_field('status').choices)[to]
    msg = (note.strip()[:140] if note else f'Status is now: {label}.')
    notify(t.requester, f'{t.ticket_number} is {label.lower()}', msg + (' Please tell us if this helped.' if to == 'resolved' else ''), 'support', link_for(t.requester, t))
    return t


@transaction.atomic
def assign(user, t, owner, priority=None, due_at=None):
    if user.role != Role.ADMIN:
        raise ServiceError('Only an administrator assigns tickets.', 403)
    if t.status == 'closed':
        raise ServiceError('This ticket is closed.', 409)
    if owner is not None and owner.role not in (Role.ADMIN, Role.TRAINER):
        raise ServiceError('A ticket can be owned by an administrator or a trainer.')
    if owner is not None and owner.role == Role.TRAINER and t.category != 'trainer_support':
        raise ServiceError('Trainers only handle trainer-support tickets.')
    if owner is not None and (t.owner_id != owner.pk):
        t.owner = owner
        if t.status == 'open':
            _move(t, user, 'assigned', f'Assigned to {owner.full_name}')
        else:
            _event(t, user, 'assigned', t.status, t.status, f'Assigned to {owner.full_name}')
        notify(owner, f'Ticket {t.ticket_number} assigned to you', t.subject, 'support', link_for(owner, t))
    if priority and priority != t.priority:
        _event(t, user, 'priority', note=f'Priority {t.priority} to {priority}')
        t.priority = priority
        _set_due(t)
    if due_at:
        if due_at < t.created_at:
            raise ServiceError('The due date cannot be before the ticket was raised.')
        t.due_at = due_at
    t.save()
    return t


@transaction.atomic
def close(user, t):
    if t.status != 'resolved':
        raise ServiceError('Only a resolved ticket can be closed.', 409)
    if not (t.requester_id == user.pk or user.role == Role.ADMIN):
        raise ServiceError('Only the member or an administrator can close this ticket.', 403)
    _move(t, user, 'closed', 'Closed')
    t.save()
    return t


@transaction.atomic
def give_feedback(user, t, rating, comment=''):
    if t.requester_id != user.pk:
        raise ServiceError('Only the member who raised the ticket can rate it.', 403)
    if t.status not in ('resolved', 'closed'):
        raise ServiceError('You can rate a ticket once it is resolved.', 409)
    if t.feedback_rating is not None:
        raise ServiceError('You have already rated this ticket.', 409)
    if not 1 <= int(rating) <= 5:
        raise ServiceError('Choose a rating from 1 to 5.')
    t.feedback_rating, t.feedback_comment = int(rating), (comment or '')[:500]
    _event(t, user, 'feedback', note=f'Rated {rating}/5')
    t.save()
    if t.owner:
        notify(t.owner, f'Feedback on {t.ticket_number}', f'Rated {rating}/5. {t.feedback_comment}'[:200], 'support', link_for(t.owner, t))
    return t


def is_overdue(t):
    return bool(t.due_at and t.status in OPEN_STATES and t.due_at < timezone.now())


def stats():
    qs = SupportTicket.objects.all()
    now = timezone.now()
    done = qs.filter(resolved_at__isnull=False)
    hours = [(t.resolved_at - t.created_at).total_seconds() / 3600 for t in done.only('created_at', 'resolved_at')]
    fr = [(t.first_response_at - t.created_at).total_seconds() / 3600 for t in qs.filter(first_response_at__isnull=False).only('created_at', 'first_response_at')]
    return {'by_status': {r['status']: r['n'] for r in qs.values('status').annotate(n=Count('id'))},
            'by_category': {r['category']: r['n'] for r in qs.values('category').annotate(n=Count('id'))},
            'open': qs.filter(status__in=OPEN_STATES).count(), 'unassigned': qs.filter(status='open', owner__isnull=True).count(),
            'overdue': qs.filter(status__in=OPEN_STATES, due_at__lt=now).count(),
            'avg_resolution_hours': round(sum(hours) / len(hours), 1) if hours else None, 'avg_first_response_hours': round(sum(fr) / len(fr), 1) if fr else None,
            'avg_rating': (lambda a: round(a, 2) if a is not None else None)(qs.aggregate(a=Avg('feedback_rating'))['a']), 'rated': qs.filter(feedback_rating__isnull=False).count()}


def close_stale_resolved(days=REOPEN_DAYS):
    """Run daily. A resolved ticket the member has not reopened for a week is closed."""
    n = 0
    for t in SupportTicket.objects.filter(status='resolved', resolved_at__lt=timezone.now() - timedelta(days=days)):
        _move(t, None, 'closed', 'Closed automatically after a week with no reply')
        t.save()
        n += 1
    return n


def remind_overdue():
    """Run hourly or daily. Owners (or administrators for unowned tickets) get one reminder per ticket per day."""
    from apps.notifications.services import notify_role
    sent = 0
    for t in SupportTicket.objects.filter(status__in=OPEN_STATES, due_at__lt=timezone.now()).select_related('owner'):
        key = f'support:overdue:{t.pk}:{timezone.localdate()}'
        if t.owner:
            sent += len(notify(t.owner, f'{t.ticket_number} is overdue', t.subject, 'support', link_for(t.owner, t), key))
        else:
            sent += len(notify_role(Role.ADMIN, f'{t.ticket_number} is overdue and unassigned', t.subject, 'support', f'/admin/support/{t.pk}', key))
    return sent
