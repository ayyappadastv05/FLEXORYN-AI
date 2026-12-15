"""Thin Gemini REST client. The key comes from the GEMINI_API_KEY environment variable and is never logged or returned."""
import base64
import json
import logging

import requests
from django.conf import settings

from apps.audit.services import get_setting

log = logging.getLogger(__name__)
ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'


class GeminiUnavailable(Exception):
    """Raised for any reason Gemini cannot answer: no key, disabled, network, bad response."""


def is_configured():
    return bool(settings.GEMINI_API_KEY) and bool(get_setting('ai_enabled', True))


def _call(payload):
    if not is_configured():
        raise GeminiUnavailable('Gemini is not configured or has been switched off.')
    try:
        r = requests.post(ENDPOINT.format(model=settings.GEMINI_MODEL), json=payload, timeout=settings.GEMINI_TIMEOUT_SECONDS,
                          headers={'x-goog-api-key': settings.GEMINI_API_KEY, 'Content-Type': 'application/json'})
        r.raise_for_status()
        parts = r.json()['candidates'][0]['content']['parts']
        return ''.join(p.get('text', '') for p in parts)
    except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
        log.warning('Gemini call failed: %s', exc.__class__.__name__)  # class only, never the URL or key
        raise GeminiUnavailable('Gemini did not return a usable answer.') from exc


def generate_json(system, prompt, image_bytes=None, mime='image/jpeg', temperature=0.2):
    parts = [{'text': prompt}]
    if image_bytes:
        parts.append({'inline_data': {'mime_type': mime, 'data': base64.b64encode(image_bytes).decode()}})
    text = _call({'system_instruction': {'parts': [{'text': system}]}, 'contents': [{'role': 'user', 'parts': parts}],
                  'generationConfig': {'temperature': temperature, 'responseMimeType': 'application/json'}})
    try:
        return json.loads(text)
    except ValueError as exc:
        raise GeminiUnavailable('Gemini returned text that is not valid JSON.') from exc


def generate_text(system, contents, temperature=0.4):
    """contents: list of {"role": "user"|"model", "text": str}."""
    return _call({'system_instruction': {'parts': [{'text': system}]},
                  'contents': [{'role': c['role'], 'parts': [{'text': c['text']}]} for c in contents],
                  'generationConfig': {'temperature': temperature, 'maxOutputTokens': 700}}).strip()
