"""Email and phone normalisation, so the same person is always found the same way. Sign-in codes go to email only; the phone number is a contact detail."""
import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

DEFAULT_COUNTRY_CODE = '+91'


def normalize_email(value):
    value = (value or '').strip().lower()
    try:
        validate_email(value)
    except ValidationError:
        return None
    return value


def normalize_phone(value):
    """Return the number as +<country><digits>, or None when it is not a plausible phone number.
    A bare 10-digit Indian mobile number (starts with 6-9) gets +91."""
    raw = (value or '').strip()
    if not raw or re.search(r'[^0-9+\-\s().]', raw):
        return None
    digits = re.sub(r'\D', '', raw)
    if raw.lstrip('( ').startswith('+'):
        return f'+{digits}' if 8 <= len(digits) <= 15 else None
    if len(digits) == 10 and digits[0] in '6789':
        return DEFAULT_COUNTRY_CODE + digits
    if len(digits) == 11 and digits[0] == '0' and digits[1] in '6789':
        return DEFAULT_COUNTRY_CODE + digits[1:]
    if len(digits) == 12 and digits.startswith('91') and digits[2] in '6789':
        return '+' + digits
    return None


def mask(destination):
    name, _, domain = destination.partition('@')
    return f'{name[:1]}{"*" * max(len(name) - 1, 2)}@{domain}'
