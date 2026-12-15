import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal

import pytest

from apps.audit.models import AuditLog
from apps.core.utils import today
from apps.memberships.models import Membership, Payment
from apps.memberships.services import run_membership_housekeeping
from apps.notifications.models import Notification

from .conftest import client_for
from .factories import give_membership, make_offer, make_plan

pytestmark = pytest.mark.django_db


@pytest.fixture
def plan(db):
    return make_plan()


def pay(c, plan_id, coupon=None):
    """Drive the real client flow: create order, mock checkout, verify."""
    body = {'plan': plan_id}
    if coupon:
        body['coupon_code'] = coupon
    order = c.post('/api/payments/create-order/', body, format='json')
    assert order.status_code == 201, order.data
    chk = c.post('/api/payments/mock-checkout/', {'order_id': order.data['order_id'], 'outcome': 'success'}, format='json').data
    return order, c.post('/api/payments/verify/', {k: chk[k] for k in ('order_id', 'payment_id', 'signature')}, format='json')


def test_plans_visible_to_all_roles_but_only_admin_edits(as_client, as_trainer, as_maint, as_admin, plan):
    for c in (as_client, as_trainer, as_maint, as_admin):
        assert [p['name'] for p in c.get('/api/plans/').data] == ['Monthly']
    body = {'name': 'Yearly', 'duration_days': 365, 'price': '12000', 'features': ['All equipment', ' ']}
    for c in (as_client, as_trainer, as_maint):
        assert c.post('/api/plans/', body, format='json').status_code == 403
    r = as_admin.post('/api/plans/', body, format='json')
    assert r.status_code == 201 and r.data['features'] == ['All equipment']
    assert as_admin.post('/api/plans/', {**body, 'name': 'Bad', 'price': '0'}, format='json').status_code == 400


def test_used_plan_is_deactivated_not_deleted(as_admin, as_client, plan):
    pay(as_client, plan.pk)
    assert as_admin.delete(f'/api/plans/{plan.pk}/').status_code == 204
    plan.refresh_from_db()
    assert plan.is_active is False and Payment.objects.count() == 1
    assert as_client.get('/api/plans/').data == []  # hidden from clients once retired


def test_full_payment_flow_activates_membership(as_client, as_admin, client_user, plan):
    order, verify = pay(as_client, plan.pk)
    assert order.data['gateway']['mode'] == 'mock' and str(order.data['amount']) == '1500.00'
    assert verify.status_code == 200 and verify.data['status'] == 'paid' and verify.data['receipt_no'].startswith('FNX-')
    me = as_client.get('/api/me/membership/').data
    assert me['state'] == 'active' and me['days_left'] == 29
    assert Membership.objects.get().end_date == today() + timedelta(days=29)
    assert Notification.objects.filter(user=client_user, category='membership').exists()
    assert AuditLog.objects.filter(action='payment.paid').exists()
    pk = client_user.client_profile.pk
    assert as_admin.get(f'/api/clients/{pk}/').data['membership_status'] == 'active'
    receipt = as_client.get(f'/api/payments/{verify.data["id"]}/receipt/').data
    assert str(receipt['amount_paid']) == '1500.00' and receipt['client'] == 'Chitra Client'


def test_amount_comes_from_the_server_never_the_browser(as_client, plan):
    r = as_client.post('/api/payments/create-order/', {'plan': plan.pk, 'amount': '1.00', 'amount_paise': 100}, format='json')
    assert r.status_code == 201 and Payment.objects.get().amount == Decimal('1500.00')


def test_tampered_signature_does_not_activate(as_client, client_user, plan):
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    r = as_client.post('/api/payments/verify/', {'order_id': order['order_id'], 'payment_id': 'pay_fake', 'signature': 'deadbeef'}, format='json')
    assert r.status_code == 400
    assert not Membership.objects.exists() and Payment.objects.get().status == 'created'
    assert AuditLog.objects.filter(action='payment.signature_rejected').exists()


def test_frontend_cannot_claim_success_without_proof(as_client, plan):
    """Even a 'successful' looking payload with no real signature must not create a membership."""
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    for sig in ('', 'x' * 64, 'success'):
        r = as_client.post('/api/payments/verify/', {'order_id': order['order_id'], 'payment_id': 'pay_1', 'signature': sig or 'x'}, format='json')
        assert r.status_code == 400
    assert Membership.objects.count() == 0


def test_cannot_verify_another_clients_payment(as_client, other_client_user, plan):
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    chk = as_client.post('/api/payments/mock-checkout/', {'order_id': order['order_id']}, format='json').data
    other = client_for(other_client_user)
    r = other.post('/api/payments/verify/', {k: chk[k] for k in ('order_id', 'payment_id', 'signature')}, format='json')
    assert r.status_code == 404 and Membership.objects.count() == 0
    assert other.post('/api/payments/mock-checkout/', {'order_id': order['order_id']}, format='json').status_code == 404


def test_verify_is_idempotent(as_client, plan):
    order, first = pay(as_client, plan.pk)
    chk = {'order_id': order.data['order_id'], 'payment_id': first.data['gateway_payment_id'], 'signature': Payment.objects.get().gateway_signature}
    assert as_client.post('/api/payments/verify/', chk, format='json').status_code == 200
    assert Membership.objects.count() == 1


def test_renewal_extends_from_current_end_date(as_client, client_user, plan):
    give_membership(client_user, plan=plan, days=10)  # ends in 9 days
    pay(as_client, plan.pk)
    newest = Membership.objects.order_by('-end_date').first()
    assert newest.start_date == today() + timedelta(days=10)
    assert newest.end_date == today() + timedelta(days=39)


def test_failed_payment_is_recorded_and_can_retry(as_client, client_user, plan):
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    r = as_client.post('/api/payments/report-failure/', {'order_id': order['order_id'], 'reason': 'Card declined'}, format='json')
    assert r.data['status'] == 'failed' and not Membership.objects.exists()
    _, ok = pay(as_client, plan.pk)
    assert ok.data['status'] == 'paid'


def test_offer_applied_and_limited_per_client(as_client, plan):
    make_offer('DIWALI20', 20)
    q = as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'diwali20'}, format='json')
    assert q.status_code == 200 and str(q.data['amount']) == '1200.00' and str(q.data['discount_amount']) == '300.00'
    _, v = pay(as_client, plan.pk, 'DIWALI20')
    assert v.data['amount'] == '1200.00' and v.data['offer_code'] == 'DIWALI20'
    again = as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'DIWALI20'}, format='json')
    assert again.status_code == 400 and 'already used' in again.data['detail']


@pytest.mark.parametrize('kwargs,fragment', [
    ({'days_before': 20, 'days_after': -2}, 'expired'),
    ({'days_before': -3, 'days_after': 10}, 'starts on'),
    ({'is_active': False}, 'withdrawn'),
    ({'max_redemptions': 0}, 'fully redeemed'),
])
def test_invalid_offers_explain_themselves(as_client, plan, kwargs, fragment):
    make_offer('ONAM', 10, **kwargs)
    r = as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'ONAM'}, format='json')
    assert r.status_code == 400 and fragment in r.data['detail']
    assert as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'NOPE'}, format='json').status_code == 400


def test_offer_restricted_to_plans(as_client, plan):
    other = make_plan('Yearly', 365, '12000')
    make_offer('YEAR10', 10).applicable_plans.add(other)
    assert as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'YEAR10'}, format='json').status_code == 400
    assert as_client.post('/api/payments/quote/', {'plan': other.pk, 'coupon_code': 'YEAR10'}, format='json').data['amount'] == Decimal('10800.00')


def test_flat_offer_cannot_make_plan_free(as_client, plan):
    make_offer('HUGE', 99999, kind='flat')
    q = as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'HUGE'}, format='json')
    assert Decimal(q.data['amount']) >= 1


def test_coupons_can_be_disabled_in_settings(as_client, as_admin, plan):
    make_offer('DIWALI20', 20)
    as_admin.patch('/api/admin/settings/coupons_enabled/', {'value': False}, format='json')
    assert as_client.post('/api/payments/quote/', {'plan': plan.pk, 'coupon_code': 'DIWALI20'}, format='json').status_code == 400
    assert as_client.get('/api/offers/active/').data == []


def test_offers_admin_crud_and_client_listing(as_admin, as_client, plan):
    make_offer('LIVE', 5)
    make_offer('OLD', 5, days_before=30, days_after=-5)
    assert [o['code'] for o in as_client.get('/api/offers/active/').data] == ['LIVE']
    assert as_client.get('/api/offers/').status_code == 403
    body = {'code': 'new year', 'title': 'New Year', 'discount_type': 'percent', 'value': '15', 'valid_from': str(today()), 'valid_to': str(today() + timedelta(days=5))}
    assert as_admin.post('/api/offers/', body, format='json').status_code == 400  # space in the code
    assert as_admin.post('/api/offers/', {**body, 'code': 'NEWYEAR', 'value': '95'}, format='json').status_code == 400
    assert as_admin.post('/api/offers/', {**body, 'code': 'newyear'}, format='json').data['code'] == 'NEWYEAR'
    assert as_admin.post('/api/offers/', {**body, 'code': 'NEWYEAR'}, format='json').status_code == 400  # duplicate


def webhook_body(order_id, amount_paise, event='payment.captured', pid='pay_wh1'):
    return json.dumps({'event': event, 'payload': {'payment': {'entity': {'id': pid, 'order_id': order_id, 'amount': amount_paise}}}}).encode()


def sign(body, secret):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_webhook_activates_with_valid_signature_only(as_client, anon, plan, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = 'whsec_test'
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    body = webhook_body(order['order_id'], 150000)
    bad = anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE='nope')
    assert bad.status_code == 400 and not Membership.objects.exists()
    good = anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=sign(body, 'whsec_test'))
    assert good.status_code == 200 and good.data['result'] == 'paid' and Membership.objects.count() == 1
    again = anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=sign(body, 'whsec_test'))
    assert again.status_code == 200 and Membership.objects.count() == 1  # replay does not double-activate


def test_webhook_amount_mismatch_is_refused(as_client, anon, plan, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = 'whsec_test'
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    body = webhook_body(order['order_id'], 100)
    r = anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=sign(body, 'whsec_test'))
    assert r.data['result'] == 'amount-mismatch' and not Membership.objects.exists()


def test_webhook_payment_failed(as_client, anon, plan, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = 'whsec_test'
    order = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').data
    body = webhook_body(order['order_id'], 150000, 'payment.failed')
    anon.post('/api/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=sign(body, 'whsec_test'))
    assert Payment.objects.get().status == 'failed'


def test_mock_gateway_refused_when_not_allowed(as_client, plan, settings):
    settings.PAYMENT_ALLOW_MOCK = False
    r = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json')
    assert r.status_code == 503 and 'not configured' in r.data['detail']
    assert as_client.post('/api/payments/mock-checkout/', {'order_id': 'order_mock_x'}, format='json').status_code == 404


def test_razorpay_order_creation_uses_server_amount(as_client, plan, settings, monkeypatch):
    settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET = 'rzp_test_abc', 'secret123'
    sent = {}

    class FakeResp:
        def raise_for_status(self): pass
        def json(self): return {'id': 'order_RZP123'}

    def fake_post(url, **kw):
        sent.update(url=url, **kw)
        return FakeResp()
    monkeypatch.setattr('apps.memberships.gateways.requests.post', fake_post)
    r = as_client.post('/api/payments/create-order/', {'plan': plan.pk, 'amount': 1}, format='json')
    assert r.status_code == 201 and r.data['order_id'] == 'order_RZP123'
    assert sent['json']['amount'] == 150000 and sent['auth'] == ('rzp_test_abc', 'secret123')
    assert r.data['gateway'] == {'mode': 'razorpay', 'key_id': 'rzp_test_abc', 'test_mode': True}
    assert 'secret123' not in r.content.decode()
    # real razorpay signature: HMAC_SHA256(order_id|payment_id, key_secret)
    sig = sign(b'order_RZP123|pay_ok', 'secret123')
    ok = as_client.post('/api/payments/verify/', {'order_id': 'order_RZP123', 'payment_id': 'pay_ok', 'signature': sig}, format='json')
    assert ok.status_code == 200 and ok.data['status'] == 'paid'
    # mock checkout is switched off as soon as real keys exist
    assert as_client.post('/api/payments/mock-checkout/', {'order_id': 'order_RZP123'}, format='json').status_code == 404


def test_gateway_outage_creates_no_membership(as_client, plan, settings, monkeypatch):
    import requests
    settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET = 'rzp_test_abc', 'secret123'
    monkeypatch.setattr('apps.memberships.gateways.requests.post', lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError('down')))
    r = as_client.post('/api/payments/create-order/', {'plan': plan.pk}, format='json')
    assert r.status_code == 502 and Payment.objects.get().status == 'failed' and not Membership.objects.exists()


def test_payments_privacy_between_roles(as_client, as_trainer, as_maint, as_admin, other_client_user, plan):
    pay(as_client, plan.pk)
    pay(client_for(other_client_user), plan.pk)
    assert len(as_client.get('/api/payments/').data['results']) == 1
    assert len(as_admin.get('/api/payments/').data['results']) == 2
    for c in (as_trainer, as_maint):
        assert c.get('/api/payments/').status_code == 403
        assert c.get('/api/memberships/').status_code == 403
        assert c.post('/api/payments/manual/', {}, format='json').status_code == 403
    other_payment = Payment.objects.exclude(client__user__email='client@test.dev').get()
    assert as_client.get(f'/api/payments/{other_payment.pk}/').status_code == 404
    assert as_client.post(f'/api/payments/{other_payment.pk}/refund/', {'reason': 'x'}, format='json').status_code == 403
    assert as_client.get('/api/memberships/').status_code == 403


def test_trainer_and_maintenance_cannot_buy_memberships(as_trainer, as_maint, plan):
    for c in (as_trainer, as_maint):
        assert c.post('/api/payments/create-order/', {'plan': plan.pk}, format='json').status_code == 403
        assert c.get('/api/me/membership/').status_code == 403


def test_admin_refund_closes_membership(as_client, as_admin, client_user, plan):
    _, v = pay(as_client, plan.pk)
    r = as_admin.post(f'/api/payments/{v.data["id"]}/refund/', {'reason': 'Moved city'}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'refunded'
    assert Membership.objects.get().status == 'cancelled'
    assert as_client.get('/api/me/membership/').data['state'] == 'cancelled'
    assert as_admin.post(f'/api/payments/{v.data["id"]}/refund/', {'reason': 'again'}, format='json').status_code == 400
    assert AuditLog.objects.filter(action='payment.refunded').exists()


def test_admin_front_desk_payment(as_admin, client_user, plan):
    r = as_admin.post('/api/payments/manual/', {'client': client_user.client_profile.pk, 'plan': plan.pk, 'method': 'cash'}, format='json')
    assert r.status_code == 201 and r.data['gateway'] == 'manual' and r.data['status'] == 'paid'
    assert Membership.objects.count() == 1 and AuditLog.objects.filter(action='payment.manual_recorded').exists()


def test_admin_cancel_and_extend(as_admin, client_user):
    m = give_membership(client_user, days=10)
    e = as_admin.post(f'/api/memberships/{m.pk}/extend/', {'days': 5}, format='json')
    assert e.status_code == 200 and e.data['days_left'] >= 14
    c = as_admin.post(f'/api/memberships/{m.pk}/cancel/', {'reason': 'Rule violation'}, format='json')
    assert c.data['status'] == 'cancelled'
    assert as_admin.post(f'/api/memberships/{m.pk}/cancel/', {'reason': 'again'}, format='json').status_code == 400


def test_expiry_housekeeping_and_reminders(client_user, other_client_user):
    old = give_membership(client_user, days=5, start_offset=-10)   # ended 6 days ago
    soon = give_membership(other_client_user, days=3)              # ends in 2 days
    result = run_membership_housekeeping()
    old.refresh_from_db()
    assert result['expired'] == 1 and old.status == 'expired'
    assert Notification.objects.filter(user=other_client_user, title='Membership expiring soon').count() == 1
    run_membership_housekeeping()  # second run must not duplicate
    assert Notification.objects.filter(user=other_client_user, title='Membership expiring soon').count() == 1
    assert Notification.objects.filter(user=client_user, title='Membership expired').count() == 1


def test_status_reads_expired_even_before_the_job_runs(as_client, client_user):
    give_membership(client_user, days=5, start_offset=-10)
    assert as_client.get('/api/me/membership/').data['state'] == 'expired'


def test_expiring_state(as_client, client_user):
    give_membership(client_user, days=4)
    d = as_client.get('/api/me/membership/').data
    assert d['state'] == 'expiring' and d['days_left'] <= 4


def test_no_membership_state(as_client):
    d = as_client.get('/api/me/membership/').data
    assert d['state'] == 'none' and d['current'] is None
