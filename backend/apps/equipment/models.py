import secrets
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStamped
from apps.core.validators import random_upload_path, validate_image_upload

from .constants import EQUIPMENT_TYPES, OPERATIONAL, SEVERITIES, STATUS_CHOICES, availability


def new_qr_token():
    return secrets.token_urlsafe(24)  # 192 bits, unguessable; the id is never used in a QR code


BACKUP_CODE_LENGTH = 5


def new_backup_code():
    """A random 5-digit number (10000-99999, never starting with 0) that is not used by any machine yet.
    It is printed under the QR code so a machine can still be opened and reported when the camera cannot read the QR."""
    while True:
        code = str(secrets.randbelow(90000) + 10000)
        if not Equipment.objects.filter(backup_code=code).exists():
            return code


class Equipment(TimeStamped):
    code = models.CharField(max_length=30, unique=True, help_text='Asset tag printed on the machine, for example TM-03')
    name = models.CharField(max_length=120)
    equipment_type = models.CharField(max_length=30, choices=EQUIPMENT_TYPES, db_index=True)
    brand = models.CharField(max_length=80, blank=True)
    model_number = models.CharField(max_length=80, blank=True)
    serial_number = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=80, blank=True, help_text='Zone or floor area')
    installed_on = models.DateField(null=True, blank=True)
    warranty_until = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))])
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default=OPERATIONAL, db_index=True)
    status_changed_at = models.DateTimeField(auto_now_add=True)
    qr_token = models.CharField(max_length=64, unique=True, default=new_qr_token, editable=False)
    backup_code = models.CharField(max_length=BACKUP_CODE_LENGTH, unique=True, default=new_backup_code, editable=False,
                                   help_text='5-digit number printed under the QR code. Used when the QR cannot be scanned.')
    photo = models.ImageField(upload_to=random_upload_path('equipment'), null=True, blank=True, validators=[validate_image_upload])
    notes = models.TextField(blank=True, help_text='Internal notes, visible to maintenance staff and admins only')

    class Meta:
        db_table = 'equipment'
        ordering = ['equipment_type', 'code']
        indexes = [models.Index(fields=['equipment_type', 'status'])]

    @property
    def availability(self):
        return availability(self.status)

    def __str__(self):
        return f'{self.code} {self.name}'


class EquipmentUsage(TimeStamped):
    class Source(models.TextChoices):
        SCAN = 'scan', 'Logged from a QR scan'
        WORKOUT = 'workout', 'Workout log'
        MANUAL = 'manual', 'Entered by staff'

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='usage')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='equipment_usage')
    used_on = models.DateField()
    sessions = models.PositiveIntegerField(default=1)
    minutes = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.SCAN)

    class Meta:
        db_table = 'equipment_usage'
        ordering = ['-used_on', '-id']
        indexes = [models.Index(fields=['equipment', 'used_on'])]
        constraints = [models.CheckConstraint(condition=Q(minutes__lte=600), name='usage_minutes_sane')]


class EquipmentInspection(TimeStamped):
    class Result(models.TextChoices):
        PASS = 'pass', 'Pass'
        ATTENTION = 'attention', 'Needs attention'
        FAIL = 'fail', 'Fail'

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='inspections')
    inspector = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='inspections')
    inspected_at = models.DateTimeField()
    result = models.CharField(max_length=12, choices=Result.choices)
    checklist = models.JSONField(default=list, blank=True)  # [{"item": "Belt tension", "ok": true}]
    notes = models.TextField(blank=True)
    # Filled in when the inspection follows a complaint (QR workflow step 5).
    fault_report = models.ForeignKey('maintenance.FaultReport', null=True, blank=True, on_delete=models.SET_NULL, related_name='inspections')
    damage_type = models.CharField(max_length=80, blank=True)
    severity = models.CharField(max_length=10, choices=SEVERITIES, blank=True)
    safe_to_use = models.BooleanField(null=True, blank=True)
    photo = models.ImageField(upload_to=random_upload_path('inspections'), null=True, blank=True, validators=[validate_image_upload])

    class Meta:
        db_table = 'equipment_inspections'
        ordering = ['-inspected_at']
        indexes = [models.Index(fields=['equipment', 'inspected_at'])]


class EquipmentStatusHistory(models.Model):
    class Source(models.TextChoices):
        MANUAL = 'manual', 'Changed by staff'
        COMPLAINT = 'complaint', 'From a complaint'
        INSPECTION = 'inspection', 'From an inspection'
        REPAIR = 'repair', 'Repair workflow'
        RISK = 'risk', 'Risk alert'
        VERIFICATION = 'verification', 'Repair verification'
        SYSTEM = 'system', 'System'

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='status_history')
    old_status = models.CharField(max_length=24, choices=STATUS_CHOICES)
    new_status = models.CharField(max_length=24, choices=STATUS_CHOICES)
    reason = models.CharField(max_length=300, blank=True)
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.MANUAL)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'equipment_status_history'
        ordering = ['-changed_at', '-id']
        indexes = [models.Index(fields=['equipment', 'changed_at'])]


class EquipmentDowntimeInterval(models.Model):
    """One continuous period when a machine was out of use. It opens when the machine becomes unavailable and closes when it is usable again
    (or retired). These rows are what mean time to repair and availability are calculated from, so the numbers can be traced to dates."""
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='downtime_intervals')
    started_at = models.DateTimeField(db_index=True)
    ended_at = models.DateTimeField(null=True, blank=True, db_index=True)
    start_status = models.CharField(max_length=24, choices=STATUS_CHOICES)
    end_status = models.CharField(max_length=24, blank=True)
    reason = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = 'equipment_downtime_intervals'
        ordering = ['-started_at', '-id']
        indexes = [models.Index(fields=['equipment', 'started_at'])]
        constraints = [
            models.UniqueConstraint(fields=['equipment'], condition=models.Q(ended_at__isnull=True), name='one_open_downtime_per_equipment'),
            models.CheckConstraint(condition=models.Q(ended_at__isnull=True) | models.Q(ended_at__gte=models.F('started_at')), name='downtime_end_after_start'),
        ]

    @property
    def hours(self):
        from django.utils import timezone
        return round(((self.ended_at or timezone.now()) - self.started_at).total_seconds() / 3600, 2)
