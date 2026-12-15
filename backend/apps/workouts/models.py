from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.accounts.models import Goal, Level
from apps.core.models import TimeStamped
from apps.equipment.constants import EXERCISE_EQUIPMENT_CHOICES

MUSCLE_GROUPS = [('chest', 'Chest'), ('back', 'Back'), ('shoulders', 'Shoulders'), ('biceps', 'Biceps'), ('triceps', 'Triceps'), ('legs', 'Legs'),
                 ('glutes', 'Glutes'), ('core', 'Core'), ('full_body', 'Full body'), ('cardio', 'Cardio')]
RESTRICTION_TAGS = ['knee', 'lower_back', 'shoulder', 'wrist', 'ankle', 'neck', 'hip', 'elbow', 'cardiac_clearance_needed']


class Exercise(TimeStamped):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    muscle_group = models.CharField(max_length=15, choices=MUSCLE_GROUPS, db_index=True)
    secondary_muscles = models.JSONField(default=list, blank=True)
    equipment_type = models.CharField(max_length=30, choices=EXERCISE_EQUIPMENT_CHOICES, default='bodyweight', db_index=True)
    difficulty = models.CharField(max_length=15, choices=Level.choices, default=Level.BEGINNER)
    goal_tags = models.JSONField(default=list, blank=True)           # Goal values this exercise suits
    stress_tags = models.JSONField(default=list, blank=True)         # joints this exercise loads, matched against client restrictions
    video_url = models.URLField(blank=True)                          # added by staff; the system never invents demonstration links
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'exercises'
        ordering = ['name']

    @property
    def needs_equipment(self):
        return self.equipment_type != 'bodyweight'

    def __str__(self):
        return self.name


class ExerciseAlternative(TimeStamped):
    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name='alternatives')
    alternative = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name='alternative_for')
    rationale = models.CharField(max_length=200, blank=True)
    priority = models.PositiveSmallIntegerField(default=10, help_text='Lower is preferred')

    class Meta:
        db_table = 'exercise_alternatives'
        ordering = ['priority', 'id']
        constraints = [models.UniqueConstraint(fields=['exercise', 'alternative'], name='unique_alternative_pair'),
                       models.CheckConstraint(condition=~Q(exercise=models.F('alternative')), name='alternative_not_self')]


class WorkoutPlan(TimeStamped):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        ACTIVE = 'active', 'Active'
        ARCHIVED = 'archived', 'Archived'

    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='plans')
    trainer = models.ForeignKey('accounts.TrainerProfile', null=True, blank=True, on_delete=models.SET_NULL, related_name='plans')
    title = models.CharField(max_length=140)
    goal = models.CharField(max_length=30, choices=Goal.choices, default=Goal.GENERAL)
    level = models.CharField(max_length=15, choices=Level.choices, default=Level.BEGINNER)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    version = models.PositiveIntegerField(default=1)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    ai_generated = models.BooleanField(default=False)

    class Meta:
        db_table = 'workout_plans'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['client', 'status'])]


class WorkoutExercise(TimeStamped):
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.CASCADE, related_name='items')
    exercise = models.ForeignKey(Exercise, on_delete=models.PROTECT, related_name='plan_items')
    day = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(7)])
    order = models.PositiveSmallIntegerField(default=1)
    sets = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(10)])
    reps = models.CharField(max_length=12, default='10')          # "10" or "8-12" or "30s"
    weight_kg = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))])
    rest_seconds = models.PositiveSmallIntegerField(default=60)
    notes = models.CharField(max_length=200, blank=True)
    original_exercise = models.ForeignKey(Exercise, null=True, blank=True, on_delete=models.SET_NULL, related_name='+',
                                          help_text='Set when this slot was substituted because a machine was out of use')

    class Meta:
        db_table = 'workout_exercises'
        ordering = ['day', 'order', 'id']
        indexes = [models.Index(fields=['plan', 'day'])]


class WorkoutPlanRevision(models.Model):
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.CASCADE, related_name='revisions')
    version = models.PositiveIntegerField()
    snapshot = models.JSONField()
    reason = models.CharField(max_length=300, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'workout_plan_revisions'
        ordering = ['-version', '-id']
        constraints = [models.UniqueConstraint(fields=['plan', 'version'], name='unique_plan_version')]


class WorkoutProgress(TimeStamped):
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='progress')
    plan_item = models.ForeignKey(WorkoutExercise, null=True, blank=True, on_delete=models.SET_NULL, related_name='progress')
    exercise = models.ForeignKey(Exercise, on_delete=models.PROTECT, related_name='progress')
    equipment = models.ForeignKey('equipment.Equipment', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    logged_on = models.DateField()
    sets_done = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(20)])
    reps_done = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(500)])
    weight_kg = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(Decimal('0'))])
    duration_minutes = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MaxValueValidator(300)])
    completed = models.BooleanField(default=True)
    effort = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(10)])
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = 'workout_progress'
        ordering = ['-logged_on', '-id']
        indexes = [models.Index(fields=['client', 'logged_on'])]


class RecoveryRecord(TimeStamped):
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='recovery')
    recorded_on = models.DateField()
    sleep_hours = models.DecimalField(max_digits=3, decimal_places=1, validators=[MinValueValidator(Decimal('0')), MaxValueValidator(16)])
    soreness = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    fatigue = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    hydration_glasses = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MaxValueValidator(30)])
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = 'recovery_records'
        ordering = ['-recorded_on']
        constraints = [models.UniqueConstraint(fields=['client', 'recorded_on'], name='one_recovery_record_per_day')]


class BodyMeasurement(TimeStamped):
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='measurements')
    measured_on = models.DateField()
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(25), MaxValueValidator(300)])
    waist_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(40), MaxValueValidator(250)])
    chest_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(40), MaxValueValidator(250)])
    hip_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(40), MaxValueValidator(250)])
    body_fat_pct = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(2), MaxValueValidator(70)])

    class Meta:
        db_table = 'body_measurements'
        ordering = ['-measured_on']
        indexes = [models.Index(fields=['client', 'measured_on'])]


class AdaptationProposal(TimeStamped):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Waiting for trainer'
        APPROVED = 'approved', 'Approved'
        MODIFIED = 'modified', 'Approved with changes'
        REJECTED = 'rejected', 'Rejected'
        SUPERSEDED = 'superseded', 'No longer needed'

    equipment = models.ForeignKey('equipment.Equipment', on_delete=models.CASCADE, related_name='adaptation_proposals')
    plan = models.ForeignKey(WorkoutPlan, on_delete=models.CASCADE, related_name='adaptation_proposals')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    reason = models.CharField(max_length=300, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)
    resulting_version = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = 'adaptation_proposals'
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['equipment', 'plan'], condition=Q(status='pending'), name='one_pending_proposal_per_plan_and_machine')]


class AdaptationItem(TimeStamped):
    class Action(models.TextChoices):
        SUBSTITUTE = 'substitute', 'Replace with an alternative'
        KEEP = 'keep', 'Keep as is'
        REMOVE = 'remove', 'Remove from the plan'

    proposal = models.ForeignKey(AdaptationProposal, on_delete=models.CASCADE, related_name='items')
    plan_item = models.ForeignKey(WorkoutExercise, null=True, on_delete=models.SET_NULL, related_name='adaptation_items')
    original_exercise = models.ForeignKey(Exercise, null=True, on_delete=models.SET_NULL, related_name='+')  # kept even if the slot is later removed
    day = models.PositiveSmallIntegerField(default=1)
    candidates = models.JSONField(default=list)   # ranked: [{"exercise_id", "name", "score", "reasons": [...]}]
    suggested_exercise = models.ForeignKey(Exercise, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    final_action = models.CharField(max_length=12, choices=Action.choices, blank=True)
    final_exercise = models.ForeignKey(Exercise, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        db_table = 'adaptation_items'
        ordering = ['day', 'id']
