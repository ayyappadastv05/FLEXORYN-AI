from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped

# Equipment faults are a different workflow (QR scan, inspection, verification). Tickets are for everything else.
CATEGORIES = [
    ('membership_billing', 'Membership or billing'), ('trainer_support', 'Trainer support'), ('app_login', 'App or login help'),
    ('facility', 'Facility or cleanliness'), ('class_schedule', 'Classes and schedule'), ('feedback', 'Feedback or suggestion'), ('other', 'Something else'),
]
PRIORITIES = [('low', 'Low'), ('normal', 'Normal'), ('high', 'High'), ('urgent', 'Urgent')]
STATUSES = [('open', 'Open'), ('assigned', 'Assigned'), ('in_progress', 'In progress'), ('waiting_member', 'Waiting for member'), ('resolved', 'Resolved'), ('closed', 'Closed')]
# Hours to resolve, by priority. A simple service target, not a legal promise.
DUE_HOURS = {'urgent': 4, 'high': 24, 'normal': 72, 'low': 168}


class SupportTicket(TimeStamped):
    ticket_number = models.CharField(max_length=16, unique=True, blank=True, editable=False)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='support_tickets')
    category = models.CharField(max_length=24, choices=CATEGORIES)
    subject = models.CharField(max_length=140)
    description = models.TextField(max_length=3000)
    priority = models.CharField(max_length=8, choices=PRIORITIES, default='normal')
    status = models.CharField(max_length=16, choices=STATUSES, default='open', db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='owned_tickets')
    due_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.TextField(blank=True)
    first_response_at = models.DateTimeField(null=True, blank=True)
    feedback_rating = models.PositiveSmallIntegerField(null=True, blank=True)
    feedback_comment = models.CharField(max_length=500, blank=True)

    class Meta:
        db_table = 'support_tickets'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['status', 'priority']), models.Index(fields=['requester', 'status'])]
        constraints = [models.CheckConstraint(condition=models.Q(feedback_rating__isnull=True) | models.Q(feedback_rating__gte=1, feedback_rating__lte=5), name='support_rating_1_5')]

    def __str__(self):
        return self.ticket_number

    def save(self, *a, **k):
        super().save(*a, **k)
        if not self.ticket_number:
            self.ticket_number = f'SUP-{self.pk:06d}'
            super().save(update_fields=['ticket_number'])


class TicketMessage(TimeStamped):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name='messages')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    body = models.TextField(max_length=3000)
    is_internal = models.BooleanField(default=False, help_text='Staff-only note. The member never sees it.')

    class Meta:
        db_table = 'support_messages'
        ordering = ['created_at', 'id']


class TicketEvent(TimeStamped):
    """The status timeline: who moved the ticket, from what to what, and when."""
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=24)          # created, status, assigned, priority, feedback
    from_status = models.CharField(max_length=16, blank=True)
    to_status = models.CharField(max_length=16, blank=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = 'support_events'
        ordering = ['created_at', 'id']
