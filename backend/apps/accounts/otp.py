"""One-time codes: issue, check, expire. Rules: 6 digits, one use, 5 minutes, 5 wrong tries, 30 s between sends, 6 sends per hour."""
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import ServiceError

from . import otp_delivery
from .models import OneTimeCode

log = logging.getLogger(__name__)
LENGTH = 6
MAX_ATTEMPTS = 5
HOURLY_CAP = 6


def _hash(destination, purpose, code):
    msg = f'{destination}|{purpose}|{code}'.encode()
    return hmac.new(settings.SECRET_KEY.encode(), msg, hashlib.sha256).hexdigest()


def issue(destination, purpose):
    """Create and send a code. Returns (record, plain_code, resend_in_seconds). Raises ServiceError when sending too fast."""
    now = timezone.now()
    latest = OneTimeCode.objects.filter(destination=destination, purpose=purpose).order_by('-created_at').first()
    cooldown = settings.OTP_RESEND_SECONDS
    if latest and latest.consumed_at is None and latest.expires_at > now and (now - latest.created_at).total_seconds() < cooldown:
        wait = int(cooldown - (now - latest.created_at).total_seconds()) + 1
        raise ServiceError(f'A code was just sent. You can ask for another in {wait} seconds.', 429)
    if OneTimeCode.objects.filter(destination=destination, purpose=purpose, created_at__gte=now - timedelta(hours=1)).count() >= HOURLY_CAP:
        raise ServiceError('Too many codes were requested. Please try again in an hour.', 429)
    code = ''.join(secrets.choice('0123456789') for _ in range(LENGTH))
    with transaction.atomic():
        OneTimeCode.objects.filter(destination=destination, purpose=purpose, consumed_at__isnull=True).update(consumed_at=now)  # older codes stop working
        rec = OneTimeCode.objects.create(channel='email', destination=destination, purpose=purpose, code_hash=_hash(destination, purpose, code),
                                         expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS))
    # Who may be shown the code on screen: demo accounts (their @fitnexa.demo address cannot receive mail), and anyone while a demo
    # server has no working email. A server whose email works sends the real mail and shows nothing.
    rec.reveal = False
    if settings.DEMO_MODE and destination.lower().endswith('@fitnexa.demo'):
        rec.reveal = True
    elif settings.DEMO_MODE and not otp_delivery.is_live():
        rec.reveal = True
    else:
        try:
            otp_delivery.send_email(destination, code, purpose)
        except otp_delivery.OtpDeliveryError as exc:
            if not settings.DEMO_MODE:
                rec.delete()
                raise ServiceError(f'{exc} Please try again in a few minutes.', 503)
            log.warning('Email could not be sent, so the demo code is shown on screen instead: %s', exc)
            rec.reveal = True
    return rec, code, cooldown


def check(destination, purpose, code):
    """True when the code is right. Wrong tries are counted; after 5 the code is dead. A right code works once."""
    code = (code or '').strip()
    now = timezone.now()
    with transaction.atomic():
        rec = (OneTimeCode.objects.select_for_update().filter(destination=destination, purpose=purpose, consumed_at__isnull=True, expires_at__gt=now)
               .order_by('-created_at').first())
        if rec is None:
            return False
        rec.attempts += 1
        ok = len(code) == LENGTH and code.isdigit() and hmac.compare_digest(rec.code_hash, _hash(destination, purpose, code))
        if ok or rec.attempts >= MAX_ATTEMPTS:
            rec.consumed_at = now
        rec.save(update_fields=['attempts', 'consumed_at', 'updated_at'])
        return ok
