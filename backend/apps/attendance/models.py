from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStamped


class GymGate(TimeStamped):
    """An entrance. The check-in QR shown at a gate is short-lived and signed, and is unrelated to any equipment QR token."""
    name = models.CharField(max_length=60, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'gym_gates'
        ordering = ['name']

    def __str__(self):
        return self.name


class AttendanceEvent(TimeStamped):
    class Source(models.TextChoices):
        GATE_QR = 'gate_qr', 'Entrance QR'
        MANUAL = 'manual', 'Reception (manual)'

    class Status(models.TextChoices):
        OPEN = 'open', 'Inside'
        CLOSED = 'closed', 'Checked out'
        AUTO_CLOSED = 'auto_closed', 'Closed automatically'

    member = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='attendance')
    gate = models.ForeignKey(GymGate, null=True, blank=True, on_delete=models.SET_NULL, related_name='events')
    checked_in_at = models.DateTimeField(db_index=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.GATE_QR)
    out_source = models.CharField(max_length=12, choices=Source.choices, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')   # set for manual entries
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = 'attendance_events'
        ordering = ['-checked_in_at', '-id']
        constraints = [
            # The database itself refuses a second open session, so two fast scans cannot both succeed.
            models.UniqueConstraint(fields=['member'], condition=Q(checked_out_at__isnull=True), name='one_open_session_per_member'),
            models.CheckConstraint(condition=Q(checked_out_at__isnull=True) | Q(checked_out_at__gte=models.F('checked_in_at')), name='checkout_after_checkin'),
        ]

    @property
    def minutes(self):
        if self.checked_out_at is None or self.status == self.Status.AUTO_CLOSED:
            return None
        return int((self.checked_out_at - self.checked_in_at).total_seconds() // 60)
