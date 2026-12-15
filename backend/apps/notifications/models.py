from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Category(models.TextChoices):
        MEMBERSHIP = 'membership', 'Membership'
        PAYMENT = 'payment', 'Payment'
        WORKOUT = 'workout', 'Workout'
        ADAPTATION = 'adaptation', 'Workout adaptation'
        EQUIPMENT = 'equipment', 'Equipment'
        MAINTENANCE = 'maintenance', 'Maintenance'
        COMPLAINT = 'complaint', 'Complaint'
        RISK = 'risk', 'Risk alert'
        ATTENDANCE = 'attendance', 'Attendance'
        WELLNESS = 'wellness', 'Nutrition and wellness'
        SUPPORT = 'support', 'Support'
        CHAT = 'chat', 'Messages'
        SYSTEM = 'system', 'System'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=160)
    message = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SYSTEM)
    link = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    # Prevents the same reminder being sent twice, for example "membership-expiry:12:2026-12-01".
    dedupe_key = models.CharField(max_length=120, blank=True, db_index=True)

    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['user', 'is_read'])]


# Categories a member cannot switch off, because missing them has a real cost (a payment problem, a safety notice, an admin broadcast).
ALWAYS_ON = ('payment', 'membership', 'system', 'risk')


class NotificationPreference(models.Model):
    """What a person wants to hear about. In-app notices for always-on categories are never suppressed."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notification_preference')
    muted_categories = models.JSONField(default=list, blank=True)
    quiet_start = models.TimeField(null=True, blank=True)      # reminders in this window wait; they are sent on a later run
    quiet_end = models.TimeField(null=True, blank=True)
    push_enabled = models.BooleanField(default=True)

    class Meta:
        db_table = 'notification_preferences'


class NotificationDelivery(models.Model):
    """One row per attempt to tell someone something: whether it was delivered, or why it was held back. Lets a person (and staff debugging) see why a message did not appear."""
    class Outcome(models.TextChoices):
        DELIVERED = 'delivered', 'Delivered'
        MUTED = 'suppressed_muted', 'Held back: category muted'
        QUIET = 'suppressed_quiet', 'Held back: quiet hours'
        NO_PROVIDER = 'skipped_no_provider', 'Push not available'
        PUSH_OFF = 'skipped_push_off', 'Push turned off'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notification_deliveries')
    notification = models.ForeignKey(Notification, null=True, blank=True, on_delete=models.SET_NULL, related_name='deliveries')
    category = models.CharField(max_length=20)
    title = models.CharField(max_length=160)
    channel = models.CharField(max_length=10, default='in_app')      # in_app or push
    outcome = models.CharField(max_length=24, choices=Outcome.choices)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'notification_deliveries'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['user', 'created_at'])]
