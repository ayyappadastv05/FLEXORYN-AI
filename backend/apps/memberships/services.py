"""Membership and payment rules. Money and access are decided here, on the server, never by the browser."""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.services import get_setting
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.utils import today
from apps.notifications.services import notify, notify_role

from .gateways import get_gateway, gateway_by_name
from .models import Membership, MembershipPlan, Offer, Payment

TWO = Decimal('0.01')


# ---------- reading -------------------------------------------------------------------------------------------------

def current_membership(client):
    """The active membership with the latest end date, else the most recent one of any kind, else None."""
    qs = Membership.objects.filter(client=client).select_related('plan')
    active = qs.filter(status=Membership.Status.ACTIVE, end_date__gte=today()).order_by('-end_date').first()
    return active or qs.order_by('-end_date', '-id').first()


def membership_state(client):
    """Returns a dict the UI can render directly. `state` is none, active, expiring, expired or cancelled."""
    m = current_membership(client)
    if m is None:
        return {'state': 'none', 'membership': None, 'days_left': 0}
    st = m.effective_status
    state = st
    if st == Membership.Status.ACTIVE and m.days_left <= int(get_setting('expiry_reminder_days', 7)):
        state = 'expiring'
    return {'state': state, 'membership': m, 'days_left': m.days_left}


def has_active_membership(client):
    return membership_state(client)['state'] in ('active', 'expiring')


# ---------- pricing -------------------------------------------------------------------------------------------------

def _money(x):
    return Decimal(x).quantize(TWO, rounding=ROUND_HALF_UP)


def validate_offer(client, plan, code):
    """Returns the Offer, or raises ServiceError explaining exactly why a code cannot be used."""
    if not get_setting('coupons_enabled', True):
        raise ServiceError('Offer codes are not being accepted right now.')
    offer = Offer.objects.filter(code__iexact=(code or '').strip()).first()
    if offer is None:
        raise ServiceError('That offer code does not exist.')
    if not offer.is_active:
        raise ServiceError('That offer has been withdrawn.')
    if today() < offer.valid_from:
        raise ServiceError(f'That offer starts on {offer.valid_from:%d %b %Y}.')
    if today() > offer.valid_to:
        raise ServiceError('That offer has expired.')
    if offer.applicable_plans.exists() and not offer.applicable_plans.filter(pk=plan.pk).exists():
        raise ServiceError('That offer does not apply to the selected plan.')
    used = Payment.objects.filter(offer=offer, status=Payment.Status.PAID)
    if offer.max_redemptions is not None and used.count() >= offer.max_redemptions:
        raise ServiceError('That offer has been fully redeemed.')
    if used.filter(client=client).count() >= offer.per_client_limit:
        raise ServiceError('You have already used that offer.')
    return offer


def quote(client, plan, code=None):
    if not plan.is_active:
        raise ServiceError('That plan is not available.')
    original = _money(plan.price)
    offer, discount = None, Decimal('0')
    if code and code.strip():
        offer = validate_offer(client, plan, code)
        discount = _money(original * offer.value / 100) if offer.discount_type == Offer.Kind.PERCENT else _money(offer.value)
        discount = min(discount, original - 1)  # never let a code make a plan free or negative
    return {'plan': plan, 'offer': offer, 'original_amount': original, 'discount_amount': discount, 'amount': original - discount}


# ---------- creating and settling payments ----------------------------------------------------------------------------

def create_order(client, plan, code=None):
    q = quote(client, plan, code)
    gw = get_gateway()
    payment = Payment.objects.create(client=client, plan=plan, offer=q['offer'], original_amount=q['original_amount'],
                                     discount_amount=q['discount_amount'], amount=q['amount'], gateway=gw.name)
    try:
        payment.gateway_order_id = gw.create_order(payment)
    except ServiceError:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = 'Gateway could not create the order'
        payment.add_event('server', 'order_creation_failed')
        payment.save()
        raise
    payment.add_event('server', 'order_created', amount=str(payment.amount))
    payment.save()
    return payment, gw.public_config()


def _next_receipt_no(payment):
    return f'FNX-{timezone.localdate():%Y%m}-{payment.pk:06d}'


def _activate(payment, source):
    """Mark a payment paid and create the membership. Caller holds a row lock on the payment."""
    if payment.status == Payment.Status.PAID and payment.membership_id:
        return payment.membership
    client = payment.client
    existing = Membership.objects.filter(client=client, status=Membership.Status.ACTIVE, end_date__gte=today()).order_by('-end_date').first()
    start = max(today(), existing.end_date + timedelta(days=1)) if existing else today()
    end = start + timedelta(days=payment.plan.duration_days - 1)
    membership = Membership.objects.create(client=client, plan=payment.plan, start_date=start, end_date=end)
    payment.status = Payment.Status.PAID
    payment.paid_at = timezone.now()
    payment.membership = membership
    payment.failure_reason = ''
    payment.receipt_no = payment.receipt_no or _next_receipt_no(payment)
    payment.add_event(source, 'paid')
    payment.save()
    audit(None, 'payment.paid', payment, actor_label=source, amount=str(payment.amount), membership=membership.pk)
    notify(client.user, 'Membership active',
           f'Your {payment.plan.name} membership is active until {end:%d %b %Y}. Receipt {payment.receipt_no}.', 'membership', '/client/membership')
    notify_role(Role.ADMIN, 'Payment received', f'{client.user.full_name} paid ₹{payment.amount} for {payment.plan.name}.', 'payment',
                '/admin/payments', dedupe_key=f'payment-paid-{payment.pk}')
    # The receipt goes to the member's own email once the payment is safely saved.
    from . import receipts
    transaction.on_commit(lambda: receipts.send_receipt_email(Payment.objects.select_related('client__user', 'plan', 'offer', 'membership').get(pk=payment.pk)))
    return membership


def verify_payment(user, order_id, payment_id, signature):
    """Called by the client after checkout. Only a valid gateway signature activates anything."""
    rejected = None
    with transaction.atomic():
        payment = Payment.objects.select_for_update(of=('self',)).select_related('client__user', 'plan').filter(gateway_order_id=order_id).first()
        if payment is None or payment.client.user_id != user.pk:
            raise ServiceError('We could not find that payment.', 404)
        if payment.status == Payment.Status.PAID:
            return payment  # idempotent: a repeat call changes nothing
        if payment.status == Payment.Status.REFUNDED:
            raise ServiceError('This payment was refunded.')
        if gateway_by_name(payment.gateway).verify_signature(order_id, payment_id, signature):
            payment.gateway_payment_id = payment_id
            payment.gateway_signature = signature
            _activate(payment, 'client-verified-signature')
            return payment
        rejected = payment
    # Recorded after the transaction so the evidence survives the refusal.
    rejected.add_event('client', 'signature_rejected', payment_id=str(payment_id)[:64])
    rejected.save(update_fields=['events', 'updated_at'])
    audit(user, 'payment.signature_rejected', rejected, order=order_id)
    raise ServiceError('Payment verification failed. If money was deducted it will be reconciled automatically; contact the front desk if it is not.')


def report_failure(user, order_id, reason=''):
    with transaction.atomic():
        payment = Payment.objects.select_for_update(of=('self',)).filter(gateway_order_id=order_id).first()
        if payment is None or payment.client.user_id != user.pk:
            raise ServiceError('We could not find that payment.', 404)
        if payment.status != Payment.Status.CREATED:
            return payment
        payment.status = Payment.Status.FAILED
        payment.failure_reason = (reason or 'Payment was not completed')[:200]
        payment.add_event('client', 'failed', reason=payment.failure_reason)
        payment.save()
    notify(user, 'Payment not completed', 'Your payment did not go through. You have not been charged for a membership. You can try again anytime.', 'payment', '/client/membership')
    return payment


def handle_webhook_event(payload):
    """Razorpay webhook. Signature has already been verified by the view. Idempotent."""
    event = payload.get('event', '')
    entity = (payload.get('payload', {}).get('payment', {}) or {}).get('entity', {}) or {}
    order_id, payment_id = entity.get('order_id'), entity.get('id', '')
    if not order_id:
        return 'ignored'
    with transaction.atomic():
        payment = Payment.objects.select_for_update(of=('self',)).select_related('client__user', 'plan').filter(gateway_order_id=order_id).first()
        if payment is None:
            return 'unknown-order'
        if event in ('payment.captured', 'order.paid'):
            if entity.get('amount') is not None and int(entity['amount']) != int(payment.amount * 100):
                payment.add_event('webhook', 'amount_mismatch', got=entity.get('amount'))
                payment.save(update_fields=['events', 'updated_at'])
                audit(None, 'payment.amount_mismatch', payment, actor_label='webhook')
                return 'amount-mismatch'
            if payment.status == Payment.Status.REFUNDED:
                return 'ignored'
            payment.gateway_payment_id = payment.gateway_payment_id or payment_id
            _activate(payment, 'webhook')
            return 'paid'
        if event == 'payment.failed' and payment.status == Payment.Status.CREATED:
            payment.status = Payment.Status.FAILED
            payment.failure_reason = ((entity.get('error_description') or 'Payment failed'))[:200]
            payment.add_event('webhook', 'failed')
            payment.save()
            return 'failed'
    return 'ignored'


def record_manual_payment(admin_user, client, plan, method_note='cash', request=None):
    """Front-desk payment (cash, card machine). Admin only, fully audited."""
    if not plan.is_active:
        raise ServiceError('That plan is not available.')
    with transaction.atomic():
        payment = Payment.objects.create(client=client, plan=plan, original_amount=_money(plan.price), amount=_money(plan.price),
                                         gateway=Payment.Gateway.MANUAL, method_note=method_note[:60])
        payment.add_event('admin', 'recorded_manually', by=admin_user.email, method=method_note)
        _activate(payment, f'admin:{admin_user.email}')
    audit(admin_user, 'payment.manual_recorded', payment, request, amount=str(payment.amount), method=method_note)
    return payment


def refund_payment(admin_user, payment, reason, request=None):
    with transaction.atomic():
        payment = Payment.objects.select_for_update(of=('self',)).select_related('client__user', 'membership').get(pk=payment.pk)
        if payment.status != Payment.Status.PAID:
            raise ServiceError('Only paid payments can be refunded.')
        refund_id = ''
        if payment.gateway != Payment.Gateway.MANUAL:
            refund_id = gateway_by_name(payment.gateway).refund(payment)
        payment.status = Payment.Status.REFUNDED
        payment.refunded_at = timezone.now()
        payment.add_event('admin', 'refunded', by=admin_user.email, reason=reason[:200], refund_id=refund_id)
        payment.save()
        if payment.membership_id:
            m = payment.membership
            m.status = Membership.Status.CANCELLED
            m.cancelled_reason = f'Refunded: {reason}'[:200]
            m.save()
    audit(admin_user, 'payment.refunded', payment, request, reason=reason, amount=str(payment.amount))
    notify(payment.client.user, 'Payment refunded', f'₹{payment.amount} for {payment.plan.name} was refunded and the membership closed.', 'payment')
    return payment


def cancel_membership(admin_user, membership, reason, request=None):
    if membership.status != Membership.Status.ACTIVE:
        raise ServiceError('Only an active membership can be cancelled.')
    membership.status = Membership.Status.CANCELLED
    membership.cancelled_reason = reason[:200]
    membership.save()
    audit(admin_user, 'membership.cancelled', membership, request, reason=reason)
    notify(membership.client.user, 'Membership cancelled', f'Your membership was cancelled. Reason: {reason}', 'membership')
    return membership


def extend_membership(admin_user, membership, days, request=None):
    if membership.status != Membership.Status.ACTIVE:
        raise ServiceError('Only an active membership can be extended.')
    membership.end_date = membership.end_date + timedelta(days=days)
    membership.save()
    audit(admin_user, 'membership.extended', membership, request, days=days)
    notify(membership.client.user, 'Membership extended', f'Your membership now runs until {membership.end_date:%d %b %Y}.', 'membership')
    return membership


# ---------- scheduled maintenance of the data ---------------------------------------------------------------------------

def run_membership_housekeeping():
    """Mark lapsed memberships expired and send reminders. Safe to run as often as you like."""
    expired = 0
    for m in Membership.objects.filter(status=Membership.Status.ACTIVE, end_date__lt=today()).select_related('client__user', 'plan'):
        m.status = Membership.Status.EXPIRED
        m.save(update_fields=['status', 'updated_at'])
        expired += 1
        notify(m.client.user, 'Membership expired', f'Your {m.plan.name} membership ended on {m.end_date:%d %b %Y}. Renew to keep training.',
               'membership', '/client/membership', dedupe_key=f'membership-expired-{m.pk}')
    reminded = 0
    window = int(get_setting('expiry_reminder_days', 7))
    soon = Membership.objects.filter(status=Membership.Status.ACTIVE, end_date__gte=today(), end_date__lte=today() + timedelta(days=window)).select_related('client__user', 'plan')
    for m in soon:
        # skip clients who already renewed past this one
        if Membership.objects.filter(client=m.client, status=Membership.Status.ACTIVE, end_date__gt=m.end_date).exists():
            continue
        made = notify(m.client.user, 'Membership expiring soon', f'Your {m.plan.name} membership ends on {m.end_date:%d %b %Y} ({m.days_left} days left).',
                      'membership', '/client/membership', dedupe_key=f'membership-expiring-{m.pk}')
        reminded += len(made)
    return {'expired': expired, 'reminded': reminded}


def plan_summary():
    return MembershipPlan.objects.annotate(active_members=Count('memberships', filter=Q(memberships__status='active', memberships__end_date__gte=today())))
