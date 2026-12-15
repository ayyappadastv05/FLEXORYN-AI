from apps.core.utils import client_ip

from .models import AuditLog, SystemSetting


def log(actor, action, target=None, request=None, **detail):
    """Write an audit entry. `target` may be a model instance or a (type, id) tuple."""
    target_type = target_id = ''
    if target is not None:
        if isinstance(target, tuple):
            target_type, target_id = target[0], str(target[1])
        else:
            target_type, target_id = target.__class__.__name__, str(getattr(target, 'pk', ''))
    actor = actor if actor is not None and getattr(actor, 'is_authenticated', False) else None
    return AuditLog.objects.create(
        actor=actor, actor_label=(actor.email if actor else detail.pop('actor_label', 'system')), action=action,
        target_type=target_type, target_id=target_id, detail=detail, ip_address=client_ip(request))


# Admin-editable settings with their defaults and descriptions.
DEFAULT_SETTINGS = {
    'gym_name': ('Flexoryn Fitness Club', 'Name shown across the application'),
    'gym_hours': ('Mon-Sat 5:30 am to 10:00 pm, Sun 7:00 am to 1:00 pm', 'Opening hours shown to clients and in the assistant'),
    'coupons_enabled': (True, 'Allow clients to use offer codes at checkout'),
    'adaptation_trigger_statuses': (['under_repair', 'awaiting_parts', 'verification_pending', 'unavailable', 'retired'], 'Equipment statuses that trigger workout adaptation'),
    'require_repair_verification': (True, 'A repaired machine returns to service only after a separate safety verification'),
    'maintenance_can_verify': (False, 'Let a technician verify another technician\'s repair. When off, only an admin can verify'),
    'risk_medium_threshold': (35, 'Risk score at which equipment is rated Medium'),
    'risk_high_threshold': (65, 'Risk score at which equipment is rated High'),
    'inspection_interval_days': (90, 'Days between routine inspections before one is overdue'),
    'expiry_reminder_days': (7, 'Days before expiry that membership reminders start'),
    'chat_daily_limit': (30, 'Assistant messages allowed per user per day'),
    'repair_approval_threshold': (5000, 'Repairs costing more than this (INR) need admin approval before equipment returns to service'),
    'ai_enabled': (True, 'Allow calls to the Gemini API (rule-based fallbacks always work)'),
}


def get_setting(key, default=None):
    row = SystemSetting.objects.filter(key=key).first()
    if row is not None:
        return row.value
    if key in DEFAULT_SETTINGS:
        return DEFAULT_SETTINGS[key][0]
    return default


def all_settings():
    stored = {s.key: s for s in SystemSetting.objects.all()}
    out = []
    for key, (default, desc) in DEFAULT_SETTINGS.items():
        out.append({'key': key, 'value': stored[key].value if key in stored else default, 'description': desc, 'is_default': key not in stored})
    return out
