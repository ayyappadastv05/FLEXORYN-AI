from django.db import models

from apps.core.models import TimeStamped


class HomeExercise(TimeStamped):
    """An exercise the camera can follow at home: its instructions and the reference conditions (angles and limits) used to count reps and give feedback."""
    class Difficulty(models.TextChoices):
        BEGINNER = 'beginner', 'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'

    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    difficulty = models.CharField(max_length=20, choices=Difficulty.choices, default=Difficulty.BEGINNER)
    camera_view = models.CharField(max_length=10, default='side')
    body_part = models.CharField(max_length=20, blank=True, default='', db_index=True)   # legs, glutes, chest, back, shoulders, arms, core
    muscles = models.JSONField(default=list)
    instructions = models.JSONField(default=list)
    tips = models.JSONField(default=list)
    config = models.JSONField(default=dict)           # reference conditions, see catalog.py
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'home_exercises'
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name


class HomeWorkoutSettings(TimeStamped):
    """Per-member privacy choices. The camera is only used after the member accepts the notice; summaries go to the trainer unless switched off."""
    client = models.OneToOneField('accounts.ClientProfile', on_delete=models.CASCADE, related_name='home_settings')
    camera_consent_at = models.DateTimeField(null=True, blank=True)
    share_with_trainer = models.BooleanField(default=True)

    class Meta:
        db_table = 'home_workout_settings'


class HomeAssignment(TimeStamped):
    """A home exercise a trainer asks one of their clients to do."""
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='home_assignments')
    trainer = models.ForeignKey('accounts.TrainerProfile', on_delete=models.CASCADE, related_name='home_assignments')
    exercise = models.ForeignKey(HomeExercise, on_delete=models.PROTECT, related_name='assignments')
    sets = models.PositiveSmallIntegerField(default=3)
    reps_per_set = models.PositiveSmallIntegerField(default=10)
    note = models.CharField(max_length=200, blank=True)
    due_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'home_assignments'
        ordering = ['-id']
        indexes = [models.Index(fields=['client', 'is_active'])]

    @property
    def target_reps(self):
        return self.sets * self.reps_per_set


class HomeWorkoutSession(TimeStamped):
    """One finished home workout. Only the summary is stored; no video or images are ever kept."""
    class Source(models.TextChoices):
        CAMERA = 'camera', 'Camera'
        DEMO = 'demo', 'Simulated (no camera)'

    class Status(models.TextChoices):
        COMPLETED = 'completed', 'Completed'
        STOPPED = 'stopped', 'Stopped early'

    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='home_sessions')
    exercise = models.ForeignKey(HomeExercise, on_delete=models.PROTECT, related_name='sessions')
    assignment = models.ForeignKey(HomeAssignment, null=True, blank=True, on_delete=models.SET_NULL, related_name='sessions')
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.CAMERA)
    started_at = models.DateTimeField()
    duration_seconds = models.PositiveIntegerField(default=0)
    reps = models.PositiveSmallIntegerField(default=0)
    target_reps = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COMPLETED)
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = 'home_workout_sessions'
        ordering = ['-started_at', '-id']
        indexes = [models.Index(fields=['client', '-started_at'])]


class RepetitionRecord(TimeStamped):
    session = models.ForeignKey(HomeWorkoutSession, on_delete=models.CASCADE, related_name='rep_records')
    index = models.PositiveSmallIntegerField()
    min_angle = models.FloatField()                    # the deepest joint angle in this rep, in degrees
    duration_ms = models.PositiveIntegerField()
    issues = models.JSONField(default=list)            # codes of the posture conditions that were not satisfied

    class Meta:
        db_table = 'home_repetition_records'
        ordering = ['session', 'index']


class MovementAnalysis(TimeStamped):
    """Selected joint-angle measurements and the feedback shown during the session (worked out on the server from the repetition records)."""
    session = models.OneToOneField(HomeWorkoutSession, on_delete=models.CASCADE, related_name='analysis')
    clean_reps = models.PositiveSmallIntegerField(default=0)   # reps with no flagged condition
    avg_min_angle = models.FloatField(null=True, blank=True)
    best_min_angle = models.FloatField(null=True, blank=True)
    avg_rep_seconds = models.FloatField(null=True, blank=True)
    issue_counts = models.JSONField(default=dict)
    feedback = models.JSONField(default=list)

    class Meta:
        db_table = 'home_movement_analysis'


SOURCES = HomeWorkoutSession.Source.choices     # named so the API schema gives these two choice sets their own enum names
STATUSES = HomeWorkoutSession.Status.choices
