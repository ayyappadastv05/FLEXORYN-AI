from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStamped
from apps.core.utils import today


class MembershipPlan(TimeStamped):
    name = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    duration_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    features = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)

    class Meta:
        db_table = 'membership_plans'
        ordering = ['duration_days', 'price']

    def __str__(self):
        return self.name


class Offer(TimeStamped):
    class Kind(models.TextChoices):
        PERCENT = 'percent', 'Percentage off'
        FLAT = 'flat', 'Flat amount off'

    code = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    discount_type = models.CharField(max_length=10, choices=Kind.choices, default=Kind.PERCENT)
    value = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    valid_from = models.DateField()
    valid_to = models.DateField()
    max_redemptions = models.PositiveIntegerField(null=True, blank=True, help_text='Blank means unlimited')
    per_client_limit = models.PositiveIntegerField(default=1)
    applicable_plans = models.ManyToManyField(MembershipPlan, blank=True, related_name='offers', help_text='Empty means all plans')
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'offers'
        ordering = ['-valid_to']
        constraints = [models.CheckConstraint(condition=Q(valid_to__gte=models.F('valid_from')), name='offer_dates_ordered')]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    @property
    def is_current(self):
        return self.is_active and self.valid_from <= today() <= self.valid_to

    def __str__(self):
        return self.code


class Membership(TimeStamped):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        EXPIRED = 'expired', 'Expired'
        CANCELLED = 'cancelled', 'Cancelled'

    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='memberships')
    plan = models.ForeignKey(MembershipPlan, on_delete=models.PROTECT, related_name='memberships')
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    cancelled_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = 'memberships'
        ordering = ['-end_date', '-id']
        indexes = [models.Index(fields=['client', 'status', 'end_date'])]
        constraints = [models.CheckConstraint(condition=Q(end_date__gte=models.F('start_date')), name='membership_dates_ordered')]

    @property
    def effective_status(self):
        """Truth does not depend on a nightly job: an active row past its end date reads as expired."""
        if self.status == self.Status.ACTIVE and self.end_date < today():
            return self.Status.EXPIRED
        return self.status

    @property
    def days_left(self):
        return max((self.end_date - today()).days, 0) if self.effective_status == self.Status.ACTIVE else 0

    def __str__(self):
        return f'{self.client} · {self.plan} · until {self.end_date}'


class Payment(TimeStamped):
    class Status(models.TextChoices):
        CREATED = 'created', 'Created'
        PAID = 'paid', 'Paid'
        FAILED = 'failed', 'Failed'
        REFUNDED = 'refunded', 'Refunded'

    class Gateway(models.TextChoices):
        RAZORPAY = 'razorpay', 'Razorpay'
        MOCK = 'mock', 'Mock gateway (development only)'
        MANUAL = 'manual', 'Recorded at front desk'

    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.PROTECT, related_name='payments')
    plan = models.ForeignKey(MembershipPlan, on_delete=models.PROTECT, related_name='payments')
    offer = models.ForeignKey(Offer, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    membership = models.OneToOneField(Membership, on_delete=models.SET_NULL, null=True, blank=True, related_name='payment')
    original_amount = models.DecimalField(max_digits=9, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=9, decimal_places=2)
    currency = models.CharField(max_length=3, default='INR')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CREATED, db_index=True)
    gateway = models.CharField(max_length=10, choices=Gateway.choices)
    gateway_order_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    gateway_payment_id = models.CharField(max_length=64, blank=True, db_index=True)
    gateway_signature = models.CharField(max_length=128, blank=True)
    method_note = models.CharField(max_length=60, blank=True, help_text='cash, card or upi for front-desk entries')
    failure_reason = models.CharField(max_length=200, blank=True)
    receipt_no = models.CharField(max_length=30, unique=True, null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    events = models.JSONField(default=list, blank=True)  # append-only log of what happened and who said so

    class Meta:
        db_table = 'payments'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['client', 'status']), models.Index(fields=['status', 'paid_at'])]
        constraints = [models.CheckConstraint(condition=Q(amount__gte=0), name='payment_amount_not_negative')]

    def add_event(self, source, event, **extra):
        from django.utils import timezone
        self.events = [*self.events, {'at': timezone.now().isoformat(timespec='seconds'), 'source': source, 'event': event, **extra}]

    def __str__(self):
        return f'{self.receipt_no or self.gateway_order_id} · {self.amount} {self.currency} · {self.status}'
