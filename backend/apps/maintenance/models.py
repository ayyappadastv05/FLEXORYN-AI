from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStamped
from apps.core.validators import random_upload_path, validate_image_upload, validate_video_upload
from apps.equipment.constants import COMPLAINT_CATEGORIES, FAULT_CATEGORIES, PRIORITIES, STATUS_CHOICES


class Complaint(TimeStamped):
    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        IN_REVIEW = 'in_review', 'In review'
        RESOLVED = 'resolved', 'Resolved'
        DISMISSED = 'dismissed', 'Dismissed'

    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='complaints')
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='complaints')
    reporter_role = models.CharField(max_length=20)
    description = models.TextField(max_length=2000)
    safety_concern = models.BooleanField(default=False)
    category = models.CharField(max_length=16, choices=COMPLAINT_CATEGORIES, default='other')
    urgency_note = models.CharField(max_length=200, blank=True)
    photo = models.ImageField(upload_to=random_upload_path('complaints'), null=True, blank=True, validators=[validate_image_upload])
    video = models.FileField(upload_to=random_upload_path('complaints'), null=True, blank=True, validators=[validate_video_upload])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    resolution_note = models.CharField(max_length=300, blank=True)
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    accepted_at = models.DateTimeField(null=True, blank=True)

    @property
    def complaint_id(self):
        return f'CMP-{self.pk:05d}'

    class Meta:
        db_table = 'complaints'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['equipment', 'status'])]


class FaultReport(TimeStamped):
    class Source(models.TextChoices):
        COMPLAINT = 'complaint', 'Complaint'
        RISK_ALERT = 'risk_alert', 'Risk alert'
        INSPECTION = 'inspection', 'Staff inspection'

    class Confirmation(models.TextChoices):
        PENDING = 'pending', 'Waiting for staff'
        CONFIRMED = 'confirmed', 'Confirmed by staff'
        MODIFIED = 'modified', 'Modified by staff'
        REJECTED = 'rejected', 'Rejected by staff'

    class AISource(models.TextChoices):
        GEMINI = 'gemini', 'Gemini'
        RULES = 'rules', 'Rule-based'

    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='fault_reports')
    complaint = models.OneToOneField(Complaint, null=True, blank=True, on_delete=models.SET_NULL, related_name='fault_report')
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.COMPLAINT)
    description = models.TextField(max_length=2000)
    # What the AI (or the fallback rules) suggested. Always a suggestion.
    ai_category = models.CharField(max_length=24, choices=FAULT_CATEGORIES, default='unknown')
    ai_priority = models.CharField(max_length=10, choices=PRIORITIES, default='medium')
    ai_confidence = models.FloatField(default=0)
    ai_reasoning = models.TextField(blank=True)
    ai_possible_causes = models.JSONField(default=list, blank=True)
    ai_safety_note = models.CharField(max_length=300, blank=True)
    ai_source = models.CharField(max_length=10, choices=AISource.choices, default=AISource.RULES)
    image_quality = models.JSONField(default=dict, blank=True)
    # What staff decided after looking at the machine.
    confirmation_status = models.CharField(max_length=10, choices=Confirmation.choices, default=Confirmation.PENDING, db_index=True)
    confirmed_category = models.CharField(max_length=24, choices=FAULT_CATEGORIES, blank=True)
    confirmed_priority = models.CharField(max_length=10, choices=PRIORITIES, blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    confirmed_at = models.DateTimeField(null=True, blank=True)
    staff_notes = models.TextField(blank=True)
    eta_at = models.DateTimeField(null=True, blank=True, help_text='Estimated repair completion, set after inspection')

    class Meta:
        db_table = 'fault_reports'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['equipment', 'confirmation_status'])]

    @property
    def final_category(self):
        return self.confirmed_category or self.ai_category

    @property
    def final_priority(self):
        return self.confirmed_priority or self.ai_priority


class SparePart(TimeStamped):
    sku = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    compatible_types = models.JSONField(default=list, blank=True)
    quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=2)
    unit_cost = models.DecimalField(max_digits=9, decimal_places=2, default=0, validators=[MinValueValidator(Decimal('0'))])
    supplier = models.CharField(max_length=120, blank=True)

    class Meta:
        db_table = 'spare_parts'
        ordering = ['name']

    @property
    def is_low(self):
        return self.quantity <= self.reorder_level


class MaintenanceTask(TimeStamped):
    class Type(models.TextChoices):
        REPAIR = 'repair', 'Repair'
        INSPECTION = 'inspection', 'Inspection'
        PREVENTIVE = 'preventive', 'Preventive service'
        REPLACEMENT = 'replacement', 'Part replacement'

    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        ASSIGNED = 'assigned', 'Assigned'
        IN_PROGRESS = 'in_progress', 'In progress'
        AWAITING_PARTS = 'awaiting_parts', 'Waiting for parts'
        AWAITING_APPROVAL = 'awaiting_approval', 'Waiting for admin approval'
        AWAITING_VERIFICATION = 'awaiting_verification', 'Repair completed, verification pending'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    class Approval(models.TextChoices):
        NOT_REQUIRED = 'not_required', 'Not required'
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='tasks')
    fault_report = models.ForeignKey(FaultReport, null=True, blank=True, on_delete=models.SET_NULL, related_name='tasks')
    schedule = models.ForeignKey('PreventiveSchedule', null=True, blank=True, on_delete=models.SET_NULL, related_name='tasks')
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    task_type = models.CharField(max_length=12, choices=Type.choices, default=Type.REPAIR)
    priority = models.CharField(max_length=10, choices=PRIORITIES, default='medium', db_index=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN, db_index=True)
    assigned_to = models.ForeignKey('accounts.MaintenanceStaff', null=True, blank=True, on_delete=models.SET_NULL, related_name='tasks')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    due_date = models.DateField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    actual_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    resolution_notes = models.TextField(blank=True)
    approval_status = models.CharField(max_length=14, choices=Approval.choices, default=Approval.NOT_REQUIRED)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    approval_note = models.CharField(max_length=300, blank=True)
    eta_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    completion_evidence = models.ImageField(upload_to=random_upload_path('repairs'), null=True, blank=True, validators=[validate_image_upload])

    class Meta:
        db_table = 'maintenance_tasks'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', 'priority']), models.Index(fields=['equipment', 'status'])]
        constraints = [models.CheckConstraint(condition=Q(actual_cost__gte=0, estimated_cost__gte=0), name='task_costs_not_negative')]

    OPEN_STATES = ('open', 'assigned', 'in_progress', 'awaiting_parts', 'awaiting_approval', 'awaiting_verification')


class RepairVerification(TimeStamped):
    """Safety check by someone other than the technician before a repaired machine returns to service."""
    class Outcome(models.TextChoices):
        PASSED = 'passed', 'Passed'
        FAILED = 'failed', 'Failed, needs rework'

    task = models.ForeignKey('MaintenanceTask', on_delete=models.CASCADE, related_name='verifications')
    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='verifications')
    verifier = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    outcome = models.CharField(max_length=8, choices=Outcome.choices)
    safety_confirmed = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    verified_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'repair_verifications'
        ordering = ['-verified_at']


class SparePartUsage(TimeStamped):
    task = models.ForeignKey(MaintenanceTask, on_delete=models.CASCADE, related_name='parts_used')
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='usage')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_cost = models.DecimalField(max_digits=9, decimal_places=2)  # price at the time it was used

    class Meta:
        db_table = 'spare_part_usage'


class MaintenanceHistory(models.Model):
    class Kind(models.TextChoices):
        COMPLAINT = 'complaint', 'Complaint'
        FAULT = 'fault', 'Fault report'
        INSPECTION = 'inspection', 'Inspection'
        TASK = 'task', 'Task'
        REPAIR = 'repair', 'Repair'
        PREVENTIVE = 'preventive', 'Preventive service'
        PART = 'part', 'Part used'
        APPROVAL = 'approval', 'Approval'
        RISK = 'risk', 'Risk alert'

    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='maintenance_history')
    task = models.ForeignKey(MaintenanceTask, null=True, blank=True, on_delete=models.SET_NULL, related_name='history')
    kind = models.CharField(max_length=12, choices=Kind.choices)
    summary = models.CharField(max_length=300)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'maintenance_history'
        ordering = ['-occurred_at', '-id']
        indexes = [models.Index(fields=['equipment', 'occurred_at'])]


class RiskQuerySet(models.QuerySet):
    def latest_per_machine(self):
        """Each machine's newest assessment, one row per machine, ordered by machine.
        Written with a sub-query so it runs on PostgreSQL AND SQLite (DISTINCT ON is PostgreSQL-only and broke the dashboards on SQLite)."""
        newest = self.model.objects.filter(equipment=models.OuterRef('equipment')).order_by('-created_at', '-id').values('id')[:1]
        return self.filter(id=models.Subquery(newest)).select_related('equipment').order_by('equipment_id')


class MaintenanceRiskAssessment(models.Model):
    objects = RiskQuerySet.as_manager()

    class Level(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'

    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='risk_assessments')
    score = models.PositiveSmallIntegerField()
    level = models.CharField(max_length=8, choices=Level.choices, db_index=True)
    factors = models.JSONField(default=list)  # [{"name": ..., "points": ..., "detail": ...}] shown to staff as the explanation
    model_version = models.CharField(max_length=30, default='rules-v1')
    ml_score = models.FloatField(null=True, blank=True)  # filled only when a trained model passed its quality gate
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'maintenance_risk_assessments'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['equipment', 'created_at'])]


class PreventiveSchedule(TimeStamped):
    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='schedules')
    title = models.CharField(max_length=160)
    interval_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    last_done = models.DateField(null=True, blank=True)
    next_due = models.DateField()
    assigned_to = models.ForeignKey('accounts.MaintenanceStaff', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'preventive_schedules'
        ordering = ['next_due']
