from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStamped
from apps.core.storage import private_storage
from apps.core.validators import random_upload_path, validate_image_upload

SLOTS = [('breakfast', 'Breakfast'), ('lunch', 'Lunch'), ('dinner', 'Dinner'), ('snack', 'Snack')]


class ProgressPhoto(TimeStamped):
    """A private body-progress photo. Only the owner can see it, plus the assigned trainer while the member has switched photo sharing on."""
    class Kind(models.TextChoices):
        FRONT = 'front', 'Front'
        SIDE = 'side', 'Side'
        BACK = 'back', 'Back'
        OTHER = 'other', 'Other'

    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='progress_photos')
    image = models.ImageField(upload_to=random_upload_path('progress'), storage=private_storage, validators=[validate_image_upload])
    photo_type = models.CharField(max_length=8, choices=Kind.choices, default=Kind.FRONT)
    captured_on = models.DateField(db_index=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = 'progress_photos'
        ordering = ['-captured_on', '-id']


class NutritionPlan(TimeStamped):
    """A meal and water plan written by the assigned trainer. Calories are estimates, and this is not a medical diet."""
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='nutrition_plans')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    title = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    calorie_target = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(800), MaxValueValidator(6000)])
    water_goal_ml = models.PositiveIntegerField(default=2500, validators=[MinValueValidator(500), MaxValueValidator(6000)])
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'nutrition_plans'
        ordering = ['-start_date', '-id']


class MealScheduleItem(TimeStamped):
    plan = models.ForeignKey(NutritionPlan, on_delete=models.CASCADE, related_name='items')
    slot = models.CharField(max_length=10, choices=SLOTS)
    time = models.TimeField(null=True, blank=True)
    description = models.CharField(max_length=200)
    est_calories = models.PositiveIntegerField(null=True, blank=True, validators=[MaxValueValidator(3000)])
    protein_g = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(300)])
    carbs_g = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(500)])
    fat_g = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(300)])
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = 'meal_schedule_items'
        ordering = ['time', 'id']


class SupplementReminder(TimeStamped):
    """A reminder only. The trainer records what a doctor or qualified professional already advised. The app never suggests a product or a dose."""
    plan = models.ForeignKey(NutritionPlan, on_delete=models.CASCADE, related_name='supplements')
    name = models.CharField(max_length=80)
    instruction = models.CharField(max_length=200, blank=True)
    time = models.TimeField(null=True, blank=True)

    class Meta:
        db_table = 'supplement_reminders'


class MealLog(TimeStamped):
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='meal_logs')
    plan = models.ForeignKey(NutritionPlan, null=True, blank=True, on_delete=models.SET_NULL, related_name='logs')
    logged_on = models.DateField(db_index=True)
    slot = models.CharField(max_length=10, choices=SLOTS)
    description = models.CharField(max_length=200)
    calories = models.PositiveIntegerField(null=True, blank=True, validators=[MaxValueValidator(5000)])
    protein_g = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(300)])
    carbs_g = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(500)])
    fat_g = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(300)])
    is_estimate = models.BooleanField(default=True)       # false once the member has corrected the numbers from a label
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = 'meal_logs'
        ordering = ['-logged_on', 'id']
        indexes = [models.Index(fields=['client', 'logged_on'])]


class HydrationLog(TimeStamped):
    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='hydration_logs')
    logged_on = models.DateField(db_index=True)
    logged_at = models.DateTimeField()
    amount_ml = models.PositiveIntegerField(validators=[MinValueValidator(50), MaxValueValidator(2000)])

    class Meta:
        db_table = 'hydration_logs'
        ordering = ['-logged_at']
        indexes = [models.Index(fields=['client', 'logged_on'])]
