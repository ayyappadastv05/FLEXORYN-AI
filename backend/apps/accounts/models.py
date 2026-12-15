from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStamped


class Role(models.TextChoices):
    CLIENT = 'client', 'Client'
    TRAINER = 'trainer', 'Trainer'
    MAINTENANCE = 'maintenance', 'Maintenance'
    ADMIN = 'admin', 'Admin'


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError('An email address is required.')
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra):
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        extra.setdefault('role', Role.ADMIN)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, TimeStamped):
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True, validators=[RegexValidator(r'^[0-9+\-\s()]{7,20}$', 'Enter a valid phone number.')])
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CLIENT, db_index=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Django admin site access only
    must_change_password = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)  # set when a one-time code sent to the email was entered
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        ordering = ['full_name']
        constraints = [models.UniqueConstraint(fields=['phone'], condition=~models.Q(phone=''), name='uniq_user_phone_when_set')]

    def __str__(self):
        return f'{self.full_name} <{self.email}>'

    @property
    def first_name(self):
        return self.full_name.split(' ')[0] if self.full_name else ''


class OneTimeCode(TimeStamped):
    """A six-digit sign-in or registration code. Only a keyed hash is stored, never the code itself."""
    class Channel(models.TextChoices):
        EMAIL = 'email', 'Email'

    class Purpose(models.TextChoices):
        LOGIN = 'login', 'Sign in'
        REGISTER = 'register', 'Register'

    channel = models.CharField(max_length=10, choices=Channel.choices)
    destination = models.CharField(max_length=254, db_index=True)   # normalised email address
    purpose = models.CharField(max_length=10, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'one_time_codes'
        indexes = [models.Index(fields=['destination', 'purpose', '-created_at'])]


class Goal(models.TextChoices):
    WEIGHT_LOSS = 'weight_loss', 'Weight loss'
    MUSCLE_BUILDING = 'muscle_building', 'Muscle building'
    STRENGTH = 'strength', 'Strength improvement'
    GENERAL = 'general_fitness', 'General fitness'
    ENDURANCE = 'endurance', 'Endurance improvement'


class Level(models.TextChoices):
    BEGINNER = 'beginner', 'Beginner'
    INTERMEDIATE = 'intermediate', 'Intermediate'
    ADVANCED = 'advanced', 'Advanced'


LEVEL_RANK = {'beginner': 1, 'intermediate': 2, 'advanced': 3}


class TrainerProfile(TimeStamped):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='trainer_profile')
    # Human-readable identifier shown on screens and ID cards. It never replaces the primary key. Assigned on first save.
    trainer_code = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    specialization = models.CharField(max_length=120, blank=True)
    bio = models.TextField(blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(60)])
    certifications = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'trainer_profiles'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.trainer_code:
            self.trainer_code = f'FLX-T-{self.pk:04d}'
            type(self).objects.filter(pk=self.pk).update(trainer_code=self.trainer_code)

    def __str__(self):
        return self.user.full_name


class MaintenanceStaff(TimeStamped):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='maintenance_profile')
    employee_id = models.CharField(max_length=30, unique=True)
    skills = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'maintenance_staff'

    def __str__(self):
        return f'{self.user.full_name} ({self.employee_id})'


class ClientProfile(TimeStamped):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='client_profile')
    member_code = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    goal = models.CharField(max_length=30, choices=Goal.choices, default=Goal.GENERAL)
    experience_level = models.CharField(max_length=20, choices=Level.choices, default=Level.BEGINNER)
    date_of_birth = models.DateField(null=True, blank=True)
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True,
                                    validators=[MinValueValidator(80), MaxValueValidator(250)])
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True,
                                    validators=[MinValueValidator(25), MaxValueValidator(300)])
    preferences = models.TextField(blank=True)
    assigned_trainer = models.ForeignKey(TrainerProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='clients')
    # Set by the trainer after an assessment, for example ["knee", "lower_back"]. Used to exclude exercises.
    restriction_tags = models.JSONField(default=list, blank=True)
    trainer_notes = models.TextField(blank=True)
    share_measurements = models.BooleanField(default=False)
    share_photos = models.BooleanField(default=False)   # progress photos: private unless the member turns this on for their assigned trainer

    class Meta:
        db_table = 'client_profiles'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.member_code:
            self.member_code = f'FLX-M-{self.pk:04d}'
            type(self).objects.filter(pk=self.pk).update(member_code=self.member_code)

    def __str__(self):
        return self.user.full_name


class TrainerAvailability(TimeStamped):
    trainer = models.ForeignKey(TrainerProfile, on_delete=models.CASCADE, related_name='availability')
    weekday = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)])  # 0 = Monday
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        db_table = 'trainer_availability'
        ordering = ['weekday', 'start_time']
        constraints = [models.CheckConstraint(condition=models.Q(end_time__gt=models.F('start_time')), name='availability_end_after_start')]


class TrainerSession(TimeStamped):
    class Status(models.TextChoices):
        SCHEDULED = 'scheduled', 'Scheduled'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    trainer = models.ForeignKey(TrainerProfile, on_delete=models.CASCADE, related_name='sessions')
    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name='sessions')
    title = models.CharField(max_length=120, default='Training session')
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.SCHEDULED)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = 'trainer_sessions'
        ordering = ['starts_at']
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F('starts_at')), name='session_end_after_start')]
        indexes = [models.Index(fields=['trainer', 'starts_at'])]


class ClientFeedback(TimeStamped):
    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name='feedback_given')
    trainer = models.ForeignKey(TrainerProfile, on_delete=models.CASCADE, related_name='feedback_received')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)

    class Meta:
        db_table = 'client_feedback'
        ordering = ['-created_at']
