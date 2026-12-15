"""AI-assisted fault classification.

What it does: reads the reporter's words (and optionally the photo) and SUGGESTS a category, a priority and
a few possible causes. What it does not do: it never claims to see internal faults from a photo, never closes
or approves anything, and every suggestion waits for maintenance staff to confirm, modify or reject it.
If Gemini is unavailable the keyword rules below produce the suggestion and the record says so.
"""
import re

from apps.equipment.constants import FAULT_CATEGORIES, PRIORITY_RANK

from . import gemini
from .imagecheck import assess_image

CATEGORY_KEYS = [c for c, _ in FAULT_CATEGORIES]

SAFETY_WORDS = ['smoke', 'burning', 'burnt smell', 'spark', 'shock', 'electrocut', 'snapped', 'broke off', 'broken weld', 'cracked frame', 'collapsed',
                'fell off', 'came loose', 'exposed wire', 'fire', 'injur', 'hurt', 'sharp edge', 'wobbl']

RULES = [  # (category, keywords, base priority, possible causes)
    ('structural_safety', ['crack', 'bent', 'weld', 'frame', 'wobbl', 'loose bolt', 'unstable', 'collapsed', 'broke'], 'high',
     ['Loose or fatigued fasteners', 'Frame or weld stress', 'Missing or worn feet and levellers']),
    ('electrical', ['spark', 'shock', 'power', 'not turning on', "won't turn on", 'no power', 'tripped', 'burning smell', 'smoke', 'plug', 'wire'], 'high',
     ['Supply or fuse problem', 'Worn power cable or connector', 'Failed power board']),
    ('belt_motor', ['belt', 'motor', 'slipping', 'stuck', 'jerk', 'stalls', 'incline not', 'speed'], 'medium',
     ['Belt tension or wear', 'Motor brushes or controller', 'Lubrication needed']),
    ('cable_pulley', ['cable', 'pulley', 'chain', 'wire rope', 'frayed', 'rope', 'stack', 'pin'], 'high',
     ['Frayed or stretched cable', 'Worn pulley bearing', 'Selector pin damage']),
    ('noise_vibration', ['noise', 'squeak', 'grind', 'rattle', 'vibrat', 'creak', 'clunk', 'knock', 'loud'], 'medium',
     ['Dry bearings or joints', 'Loose parts', 'Worn rollers']),
    ('display_console', ['display', 'screen', 'console', 'button', 'blank', 'heart rate', 'readout', 'panel', 'touch'], 'low',
     ['Console connection', 'Worn membrane keypad', 'Sensor fault']),
    ('calibration', ['calibrat', 'reset', 'error code', 'software', 'firmware', 'inaccurate', 'wrong reading'], 'low',
     ['Needs recalibration', 'Software glitch']),
    ('wear_and_tear', ['worn', 'torn', 'peeling', 'padding', 'cushion', 'upholstery', 'grip', 'rust', 'rusty'], 'low',
     ['Normal wear', 'Upholstery or grip replacement due']),
    ('cosmetic', ['scratch', 'dent', 'paint', 'dirty', 'sticker', 'cosmetic'], 'low', ['Surface damage only']),
    ('mechanical', ['jam', 'jammed', 'hard to', 'stiff', 'seat', 'adjust', 'lever', 'pedal', 'slide', 'rail', 'lock'], 'medium',
     ['Seized or dry moving parts', 'Adjustment mechanism wear']),
]


def rules_triage(description):
    text = (description or '').lower()
    scores = {}
    for category, words, priority, causes in RULES:
        hits = [w for w in words if w in text]
        if hits:
            scores[category] = (len(hits), priority, causes, hits)
    safety_hits = [w for w in SAFETY_WORDS if re.search(re.escape(w), text)]
    if scores:
        category = max(scores, key=lambda c: (scores[c][0], PRIORITY_RANK[scores[c][1]]))
        hits, priority, causes = scores[category][0], scores[category][1], scores[category][2]
        confidence = min(0.35 + 0.15 * hits, 0.75)
        reasoning = f'Matched words in the report: {", ".join(scores[category][3][:4])}.'
    else:
        category, priority, causes, confidence = 'unknown', 'medium', ['Cannot tell from the description, needs inspection'], 0.2
        reasoning = 'The description did not match any known fault pattern, so staff need to look at the machine.'
    note = ''
    if safety_hits:
        if PRIORITY_RANK[priority] < PRIORITY_RANK['high']:
            priority = 'high'
        note = 'The report mentions a possible safety risk. Ask members to avoid the machine until staff have checked it.'
        if any(w in text for w in ('smoke', 'burning', 'spark', 'fire', 'shock', 'electrocut', 'snapped', 'collapsed')):
            priority = 'critical'
    return {'category': category, 'priority': priority, 'confidence': round(confidence, 2), 'reasoning': reasoning, 'possible_causes': causes[:4],
            'safety_note': note, 'source': 'rules'}


SYSTEM = (
    'You help a gym maintenance team triage equipment problem reports. You only have the reporter text and possibly a photo of the outside of the '
    'machine. You cannot see internal parts, motors or wiring and must never claim to. Suggest, do not decide: staff will confirm. '
    'Return JSON with keys: category (one of ' + ', '.join(CATEGORY_KEYS) + '), priority (low, medium, high, critical), confidence (0 to 1, be honest '
    'and use low values when the text is vague), reasoning (one or two sentences), possible_causes (up to 4 short strings), safety_note (empty string '
    'unless there is a risk of injury, then one sentence). If the report suggests injury risk, fire, electrical danger or structural failure, priority '
    'must be high or critical.')


def _clean_ai(data):
    if not isinstance(data, dict):
        raise ValueError('not an object')
    category = data.get('category')
    priority = data.get('priority')
    if category not in CATEGORY_KEYS or priority not in PRIORITY_RANK:
        raise ValueError('out of vocabulary')
    conf = max(0.0, min(float(data.get('confidence', 0.5)), 1.0))
    causes = [str(c)[:100] for c in (data.get('possible_causes') or [])][:4]
    return {'category': category, 'priority': priority, 'confidence': round(conf, 2), 'reasoning': str(data.get('reasoning', ''))[:500],
            'possible_causes': causes, 'safety_note': str(data.get('safety_note', ''))[:300], 'source': 'gemini'}


def triage_fault(description, equipment, photo_bytes=None):
    """Returns (suggestion dict, image_quality dict). Never raises: any AI failure falls back to rules."""
    quality = assess_image(photo_bytes) if photo_bytes else {}
    floor = rules_triage(description)  # computed always so a model can never rate a clear hazard lower than the rules do
    suggestion = floor
    if gemini.is_configured():
        try:
            prompt = (f'Equipment: {equipment.name} ({equipment.get_equipment_type_display()}), brand {equipment.brand or "unknown"}.\n'
                      f'Reporter says: """{description[:1500]}"""')
            use_image = photo_bytes if quality and quality.get('ok', False) else None
            ai = _clean_ai(gemini.generate_json(SYSTEM, prompt, image_bytes=use_image))
            if PRIORITY_RANK[floor['priority']] > PRIORITY_RANK[ai['priority']] and floor['safety_note']:
                ai['priority'], ai['safety_note'] = floor['priority'], ai['safety_note'] or floor['safety_note']
            suggestion = ai
        except (gemini.GeminiUnavailable, ValueError, TypeError):
            suggestion = floor
    return suggestion, quality
