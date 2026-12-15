"""Chat between a member and their assigned trainer. Only those two people can read or write a thread; admins and technicians cannot."""
import re

from django.utils import timezone

from apps.accounts.models import ClientProfile, Role
from apps.core.exceptions import ServiceError
from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import MAX_LENGTH, ChatMessage

_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def resolve(user, client_id=None):
    """The (client, trainer) pair this user is allowed to chat in, or a ServiceError."""
    if user.role == Role.CLIENT:
        client = ClientProfile.objects.select_related('user', 'assigned_trainer__user').get(user=user)
    elif user.role == Role.TRAINER:
        if not client_id:
            raise ServiceError('Choose a client.')
        try:
            client_id = int(str(client_id).strip())
        except (TypeError, ValueError):
            raise ServiceError('Choose a valid client.')
        if not 0 < client_id < 2**31:
            raise ServiceError('Client not found.', 404)
        client = ClientProfile.objects.select_related('user', 'assigned_trainer__user').filter(pk=client_id).first()
        if client is None:
            raise ServiceError('Client not found.', 404)
        if client.assigned_trainer is None or client.assigned_trainer.user_id != user.pk:
            raise ServiceError('This client is not assigned to you.', 403)
    else:
        raise ServiceError('Chat is between a member and their trainer.', 403)
    if client.assigned_trainer is None:
        raise ServiceError('You do not have a trainer yet. Ask the front desk to assign one, then you can message them here.', 409)
    return client, client.assigned_trainer


def thread_qs(client, trainer):
    return ChatMessage.objects.filter(client=client, trainer=trainer).select_related('sender')


def clean(body):
    body = _CONTROL.sub('', (body or '').replace('\r\n', '\n')).strip()
    if not body:
        raise ServiceError('Write a message first.')
    if len(body) > MAX_LENGTH:
        raise ServiceError(f'Messages can be up to {MAX_LENGTH} characters. Yours is {len(body)}.')
    return body


def send(user, client, trainer, body):
    body = clean(body)
    msg = ChatMessage.objects.create(client=client, trainer=trainer, sender=user, body=body)
    to_trainer = user.role == Role.CLIENT
    recipient = trainer.user if to_trainer else client.user
    link = f'/trainer/messages?client={client.pk}' if to_trainer else '/client/chat'
    preview = body if len(body) <= 140 else body[:137] + '...'
    pending = Notification.objects.filter(user=recipient, category='chat', link=link, is_read=False).first()
    if pending:   # one unread alert per conversation, showing the latest message, so a busy chat does not flood the bell
        pending.message = preview
        pending.save(update_fields=['message'])
    else:
        notify(recipient, f'New message from {user.full_name}', preview, 'chat', link)
    return msg


def mark_read(user, client, trainer):
    n = thread_qs(client, trainer).filter(read_at__isnull=True).exclude(sender=user).update(read_at=timezone.now())
    Notification.objects.filter(user=user, category='chat', is_read=False, link=(f'/trainer/messages?client={client.pk}' if user.role == Role.TRAINER else '/client/chat')).update(is_read=True)
    return n


def unread_for(user):
    """Messages sent TO this user that they have not read."""
    if user.role == Role.CLIENT:
        qs = ChatMessage.objects.filter(client__user=user, trainer=models_trainer(user))
    elif user.role == Role.TRAINER:
        qs = ChatMessage.objects.filter(trainer__user=user, client__assigned_trainer__user=user)
    else:
        return 0
    return qs.filter(read_at__isnull=True).exclude(sender=user).count()


def models_trainer(user):
    return ClientProfile.objects.filter(user=user).values_list('assigned_trainer', flat=True).first()


def threads(user):
    """A trainer's conversation list (every assigned client, busiest first) or a member's single thread."""
    if user.role == Role.CLIENT:
        client = ClientProfile.objects.select_related('assigned_trainer__user').get(user=user)
        if client.assigned_trainer is None:
            return []
        clients = ClientProfile.objects.filter(pk=client.pk)
        counterpart = lambda c: c.assigned_trainer.user.full_name   # noqa: E731
    else:
        clients = ClientProfile.objects.filter(assigned_trainer__user=user).select_related('user', 'assigned_trainer__user')
        counterpart = lambda c: c.user.full_name                    # noqa: E731
    rows = []
    for c in clients.select_related('user', 'assigned_trainer__user'):
        qs = ChatMessage.objects.filter(client=c, trainer=c.assigned_trainer)
        last = qs.select_related('sender').last()
        rows.append({'client': c.pk, 'name': counterpart(c), 'trainer': c.assigned_trainer_id,
                     'unread': qs.filter(read_at__isnull=True).exclude(sender=user).count(),
                     'last_message': last.body[:120] if last else '', 'last_at': last.created_at if last else None, 'last_from_me': bool(last and last.sender_id == user.pk)})
    rows.sort(key=lambda r: (r['last_at'] is None, -(r['last_at'].timestamp() if r['last_at'] else 0), r['name']))
    return rows
