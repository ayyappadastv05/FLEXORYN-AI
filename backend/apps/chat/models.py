from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped

MAX_LENGTH = 1000


class ChatMessage(TimeStamped):
    """One text message between a member and their assigned trainer. The thread is the pair (client, trainer): if the member is later
    given a different trainer, the new trainer starts with an empty thread and does not read the earlier conversation.
    Text only. No photos or files travel in chat, so nothing private can leak through it."""
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='chat_messages')
    trainer = models.ForeignKey('accounts.TrainerProfile', on_delete=models.CASCADE, related_name='chat_messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_messages_sent')
    body = models.TextField(max_length=MAX_LENGTH)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'chat_messages'
        ordering = ['id']
        indexes = [models.Index(fields=['client', 'trainer', 'id']), models.Index(fields=['trainer', 'read_at'])]
