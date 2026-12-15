"""One place to create notifications. In-app records always; push through FCM only when enabled."""
import logging

from django.conf import settings

from django.utils import timezone

from .models import ALWAYS_ON, Notification, NotificationDelivery, NotificationPreference

log = logging.getLogger(__name__)


def in_quiet_hours(pref, when=None):
    if not pref or not pref.quiet_start or not pref.quiet_end:
        return False
    t = timezone.localtime(when or timezone.now()).time()
    a, b = pref.quiet_start, pref.quiet_end
    return (a <= t < b) if a <= b else (t >= a or t < b)          # a window may cross midnight, e.g. 22:00 to 06:00


def notify(users, title, message, category='system', link='', dedupe_key=''):
    """Create a notification for each user (a user, an iterable of users, or a queryset), honouring their preferences.
    A muted category is not created (the delivery log records why) unless it is always-on. A reminder (anything with a dedupe key)
    that arrives in quiet hours is held back WITHOUT using up its key, so the next scheduled run can send it."""
    if users is None:
        return []
    if hasattr(users, 'pk'):
        users = [users]
    created = []
    for user in users:
        if user is None or not user.is_active:
            continue
        if dedupe_key and Notification.objects.filter(user=user, dedupe_key=dedupe_key).exists():
            continue
        pref = NotificationPreference.objects.filter(user=user).first()
        if pref and category in (pref.muted_categories or []) and category not in ALWAYS_ON:
            NotificationDelivery.objects.create(user=user, category=category, title=title[:160], outcome=NotificationDelivery.Outcome.MUTED)
            continue
        if pref and dedupe_key and in_quiet_hours(pref):
            NotificationDelivery.objects.create(user=user, category=category, title=title[:160], outcome=NotificationDelivery.Outcome.QUIET)
            continue
        n = Notification.objects.create(user=user, title=title[:160], message=message, category=category, link=link, dedupe_key=dedupe_key)
        NotificationDelivery.objects.create(user=user, notification=n, category=category, title=n.title, outcome=NotificationDelivery.Outcome.DELIVERED)
        created.append(n)
    if created and settings.FCM_ENABLED:
        _push(created)
    return created


def notify_role(role, title, message, category='system', link='', dedupe_key=''):
    from apps.accounts.models import User
    return notify(User.objects.filter(role=role, is_active=True), title, message, category, link, dedupe_key)


def notify_roles(roles, *args, **kwargs):
    out = []
    for r in roles:
        out += notify_role(r, *args, **kwargs)
    return out


def _push(notifications):
    """Extension point for Firebase Cloud Messaging. This version stores no device tokens, so nothing is sent and the log says so."""
    log.info('FCM is enabled but no device-token registry is configured; skipped %d push messages.', len(notifications))
    for n in notifications:
        pref = NotificationPreference.objects.filter(user=n.user).first()
        off = (pref is not None and not pref.push_enabled)
        NotificationDelivery.objects.create(user=n.user, notification=n, category=n.category, title=n.title, channel='push',
                                            outcome=NotificationDelivery.Outcome.PUSH_OFF if off else NotificationDelivery.Outcome.NO_PROVIDER)
