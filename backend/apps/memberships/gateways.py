"""Payment gateways behind one small interface.

RazorpayGateway talks to the real REST API (test or live keys, from environment variables).
MockGateway imitates the same order -> checkout -> signature flow so the whole path can be exercised
without keys. It is refused unless PAYMENT_ALLOW_MOCK is true, which defaults to DEBUG only.
Signature checks are always done on the server with HMAC-SHA256 and a constant-time comparison.
"""
import hashlib
import hmac
import secrets

import requests
from django.conf import settings

from apps.core.exceptions import ServiceError

RAZORPAY_API = 'https://api.razorpay.com/v1'


def to_paise(amount):
    return int((amount * 100).quantize(1))


def _hmac_hex(secret, message):
    return hmac.new(secret.encode(), message.encode() if isinstance(message, str) else message, hashlib.sha256).hexdigest()


class RazorpayGateway:
    name = 'razorpay'

    def __init__(self):
        self.key_id = settings.RAZORPAY_KEY_ID
        self.key_secret = settings.RAZORPAY_KEY_SECRET

    @property
    def auth(self):
        return (self.key_id, self.key_secret)

    def public_config(self):
        return {'mode': 'razorpay', 'key_id': self.key_id, 'test_mode': self.key_id.startswith('rzp_test_')}

    def create_order(self, payment):
        try:
            r = requests.post(f'{RAZORPAY_API}/orders', auth=self.auth, timeout=15, json={
                'amount': to_paise(payment.amount), 'currency': payment.currency, 'receipt': f'fnx-{payment.pk}',
                'notes': {'payment_id': str(payment.pk), 'client_id': str(payment.client_id)}})
            r.raise_for_status()
            return r.json()['id']
        except (requests.RequestException, KeyError, ValueError) as exc:
            raise ServiceError('The payment gateway could not create the order. Please try again shortly.', 502) from exc

    def verify_signature(self, order_id, payment_id, signature):
        expected = _hmac_hex(self.key_secret, f'{order_id}|{payment_id}')
        return hmac.compare_digest(expected, signature or '')

    def refund(self, payment):
        try:
            r = requests.post(f'{RAZORPAY_API}/payments/{payment.gateway_payment_id}/refund', auth=self.auth, timeout=15,
                              json={'amount': to_paise(payment.amount)})
            r.raise_for_status()
            return r.json().get('id', '')
        except (requests.RequestException, ValueError) as exc:
            raise ServiceError('The gateway refused or could not process the refund.', 502) from exc


class MockGateway:
    name = 'mock'

    def public_config(self):
        return {'mode': 'mock', 'key_id': 'mock', 'test_mode': True,
                'notice': 'Mock gateway for development. Configure RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to use Razorpay.'}

    def create_order(self, payment):
        return f'order_mock_{secrets.token_hex(8)}'

    @staticmethod
    def sign(order_id, payment_id):
        return _hmac_hex(settings.PAYMENT_MOCK_SECRET, f'{order_id}|{payment_id}')

    def verify_signature(self, order_id, payment_id, signature):
        return hmac.compare_digest(self.sign(order_id, payment_id), signature or '')

    def refund(self, payment):
        return f'rfnd_mock_{secrets.token_hex(6)}'


def mock_allowed():
    return bool(settings.PAYMENT_ALLOW_MOCK) and not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def get_gateway():
    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
        return RazorpayGateway()
    if settings.PAYMENT_ALLOW_MOCK:
        return MockGateway()
    raise ServiceError('Online payments are not configured on this server.', 503)


def gateway_by_name(name):
    if name == 'razorpay':
        if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
            raise ServiceError('Razorpay is not configured.', 503)
        return RazorpayGateway()
    if name == 'mock':
        if not settings.PAYMENT_ALLOW_MOCK:
            raise ServiceError('The mock gateway is disabled.', 503)
        return MockGateway()
    raise ServiceError('Unknown payment gateway.')


def webhook_secret():
    if settings.RAZORPAY_WEBHOOK_SECRET:
        return settings.RAZORPAY_WEBHOOK_SECRET
    if mock_allowed():
        return settings.PAYMENT_MOCK_SECRET
    return None


def verify_webhook(raw_body: bytes, signature: str):
    secret = webhook_secret()
    if not secret:
        raise ServiceError('Webhook secret is not configured.', 503)
    return hmac.compare_digest(_hmac_hex(secret, raw_body), signature or '')
