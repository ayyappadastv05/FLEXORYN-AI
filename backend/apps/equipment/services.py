"""Equipment status rules. Every status change goes through change_status so history, audit, alerts and
workout adaptation can never be skipped."""
import io
from datetime import timedelta

import qrcode
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.services import get_setting
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.notifications.services import notify, notify_role, notify_roles

from .constants import AVAILABLE_STATUSES, RETIRED, STATUS_LABELS, UNAVAILABLE_STATUSES
from . import downtime
from .models import Equipment, EquipmentStatusHistory, new_qr_token


def scan_url(equipment):
    return f'{settings.FRONTEND_BASE_URL}/scan/{equipment.qr_token}'


def qr_png(equipment, box_size=10):
    img = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=box_size, border=3)
    img.add_data(scan_url(equipment))
    img.make(fit=True)
    buf = io.BytesIO()
    img.make_image(fill_color='#0a0a0a', back_color='white').save(buf, format='PNG')
    return buf.getvalue()


def normalise_backup_code(text):
    """'48 213', '48-213' and ' 48213 ' all mean 48213. Anything that is not exactly 5 digits gives ''."""
    digits = ''.join(ch for ch in str(text or '') if ch.isdigit())
    return digits if len(digits) == 5 and digits[0] != '0' else ''


def format_backup_code(code):
    return f'{code[:2]} {code[2:]}' if code else ''


def find_by_backup_code(text):
    code = normalise_backup_code(text)
    return Equipment.objects.filter(backup_code=code).first() if code else None


def qr_label_png(equipment, box_size=10):
    """The QR with the machine code and the 5-digit backup number printed underneath: the picture to print and stick on the machine."""
    from PIL import Image, ImageDraw, ImageFont
    qr = Image.open(io.BytesIO(qr_png(equipment, box_size))).convert('RGB')

    def font(size, bold=True):
        for f in (f'/usr/share/fonts/truetype/dejavu/DejaVuSans{"-Bold" if bold else ""}.ttf', f'/usr/share/fonts/truetype/liberation/LiberationSans-{"Bold" if bold else "Regular"}.ttf'):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                continue
        return ImageFont.load_default(size)

    w = qr.width
    out = Image.new('RGB', (w, qr.height + 190), 'white')
    out.paste(qr, (0, 0))
    d = ImageDraw.Draw(out)
    y = qr.height
    d.text((w // 2, y + 22), f'{equipment.code}  {equipment.name}'[:34], font=font(max(18, w // 22)), fill='#0a0a0a', anchor='mm')
    d.text((w // 2, y + 68), 'QR will not scan? Enter this number:', font=font(max(15, w // 30), False), fill='#444444', anchor='mm')
    d.text((w // 2, y + 128), format_backup_code(equipment.backup_code), font=font(max(40, w // 7)), fill='#0a0a0a', anchor='mm')
    buf = io.BytesIO()
    out.save(buf, format='PNG')
    return buf.getvalue()


def regenerate_qr(equipment, user, request=None):
    equipment.qr_token = new_qr_token()
    equipment.save(update_fields=['qr_token', 'updated_at'])
    audit(user, 'equipment.qr_regenerated', equipment, request, code=equipment.code)
    return equipment


def trigger_statuses():
    return set(get_setting('adaptation_trigger_statuses', ['under_repair', 'awaiting_parts', 'verification_pending', 'unavailable', 'retired']))


def change_status(equipment, new_status, user, reason='', source=EquipmentStatusHistory.Source.MANUAL, request=None):
    """Change status, record history, alert the right roles, and hand over to workout adaptation when needed."""
    if new_status not in STATUS_LABELS:
        raise ServiceError('Unknown equipment status.')
    with transaction.atomic():
        equipment = Equipment.objects.select_for_update().get(pk=equipment.pk)
        old = equipment.status
        if old == new_status:
            raise ServiceError(f'This equipment is already {STATUS_LABELS[new_status]}.')
        if old == RETIRED and not (user is not None and user.role == Role.ADMIN):
            raise ServiceError('Retired equipment can only be reinstated by an administrator.')
        if new_status != old and new_status in UNAVAILABLE_STATUSES | {'maintenance_required'} and not reason.strip() and source == 'manual':
            raise ServiceError('Please give a short reason, it is shown to trainers and kept in the history.')
        equipment.status = new_status
        equipment.status_changed_at = timezone.now()
        equipment.save(update_fields=['status', 'status_changed_at', 'updated_at'])
        hist = EquipmentStatusHistory.objects.create(equipment=equipment, old_status=old, new_status=new_status, reason=reason[:300],
                                                     source=source, changed_by=user)
        downtime.track(equipment, old, new_status, hist.changed_at, reason)   # same timestamp as the history row, so a rebuild gives identical periods
    audit(user, 'equipment.status_changed', equipment, request, old=old, new=new_status, reason=reason, source=source)
    _after_change(equipment, old, new_status, reason)
    return equipment


def _after_change(equipment, old, new, reason):
    label = f'{equipment.name} ({equipment.code})'
    link = f'/maintenance/equipment/{equipment.pk}'
    if new not in AVAILABLE_STATUSES and new != 'complaint_received':   # a complaint already notifies maintenance itself
        notify_roles([Role.MAINTENANCE, Role.ADMIN], f'{equipment.name}: {STATUS_LABELS[new]}', f'{label} is now {STATUS_LABELS[new]}. {reason}'.strip(), 'equipment', link)
    went_down = new in UNAVAILABLE_STATUSES and old not in UNAVAILABLE_STATUSES
    came_back = new in AVAILABLE_STATUSES and old not in AVAILABLE_STATUSES
    from apps.workouts import adaptation
    if went_down:
        notify_role(Role.TRAINER, f'{equipment.name} is out of use', f'{label} is {STATUS_LABELS[new]}. {reason}'.strip(), 'equipment', '/trainer/equipment')
        members = affected_member_users(equipment)
        if members:
            notify(members, f'{equipment.name} is out of use', f'{label} is not available. Your trainer will review your plan, or ask them for an alternative.', 'equipment', '/client/workouts')
    if new in trigger_statuses() and old not in trigger_statuses():
        adaptation.on_equipment_unavailable(equipment, reason)  # builds proposals for affected workout plans, trainers decide
    if came_back:
        notify_roles([Role.TRAINER, Role.CLIENT, Role.ADMIN], f'{equipment.name} is back in service', f'{label} is available again.', 'equipment')
        adaptation.on_equipment_restored(equipment)


def affected_member_users(equipment):
    """Members whose active workout plan uses this type of machine."""
    from apps.workouts.adaptation import affected_items
    seen, users = set(), []
    for it in affected_items(equipment):
        u = it.plan.client.user
        if u.pk not in seen:
            seen.add(u.pk)
            users.append(u)
    return users


def log_usage(equipment, user, minutes, used_on=None, source='scan', sessions=1):
    from .models import EquipmentUsage
    return EquipmentUsage.objects.create(equipment=equipment, user=user, minutes=minutes, sessions=sessions,
                                         used_on=used_on or timezone.localdate(), source=source)


def record_inspection(equipment, inspector, result, checklist, notes, inspected_at=None, new_status=None, request=None):
    """Store an inspection. A failed or attention result suggests a status; the inspector decides whether to apply it."""
    from .models import EquipmentInspection
    insp = EquipmentInspection.objects.create(equipment=equipment, inspector=inspector, result=result, checklist=checklist or [],
                                              notes=notes, inspected_at=inspected_at or timezone.now())
    audit(inspector, 'equipment.inspected', equipment, request, result=result)
    from apps.maintenance.services import add_history
    add_history(equipment, 'inspection', f'Inspection: {insp.get_result_display()}. {notes}'.strip(), performed_by=inspector)
    if new_status and new_status != equipment.status:
        equipment = change_status(equipment, new_status, inspector, reason=f'Inspection result: {insp.get_result_display()}. {notes}'[:300],
                                  source=EquipmentStatusHistory.Source.INSPECTION, request=request)
    return insp


def days_since_last_inspection(equipment):
    last = equipment.inspections.order_by('-inspected_at').values_list('inspected_at', flat=True).first()
    return (timezone.now() - last).days if last else None


def inspection_overdue(equipment):
    interval = int(get_setting('inspection_interval_days', 90))
    since = days_since_last_inspection(equipment)
    if since is None:
        return timezone.now() - equipment.created_at > timedelta(days=interval)
    return since > interval
