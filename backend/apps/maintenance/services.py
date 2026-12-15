"""Maintenance workflow: complaint -> AI suggestion -> staff decision -> task -> repair -> approval -> back in service.
Every rule lives here so the API, the admin site and management commands behave identically."""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import MaintenanceStaff, Role
from apps.ai.triage import triage_fault
from apps.audit.services import get_setting
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.utils import today
from apps.equipment import services as equipment_services
from apps.equipment.constants import AVAILABLE_STATUSES, COMPLAINT_CATEGORIES, RETIRED
from apps.equipment.models import EquipmentStatusHistory
from apps.notifications.services import notify, notify_roles

from .models import Complaint, FaultReport, MaintenanceHistory, MaintenanceTask, PreventiveSchedule, RepairVerification, SparePart, SparePartUsage

T = MaintenanceTask


def add_history(equipment, kind, summary, performed_by=None, task=None, cost=0):
    return MaintenanceHistory.objects.create(equipment=equipment, kind=kind, summary=summary[:300], performed_by=performed_by, task=task, cost=cost)


def repair_threshold():
    return Decimal(str(get_setting('repair_approval_threshold', 5000)))


# ---------- complaints and AI-assisted faults ------------------------------------------------------------------------

def submit_complaint(user, equipment, description, safety_concern=False, photo=None, request=None, category='other', urgency_note='', video=None):
    description = (description or '').strip()
    if len(description) < 10:
        raise ServiceError('Please describe the problem in at least a few words so staff know what to look for.')
    if equipment.status == RETIRED:
        raise ServiceError('This equipment has been retired from the gym.')
    already = Complaint.objects.filter(equipment=equipment, reporter=user, status__in=('open', 'in_review')).first()
    if already:   # duplicate prevention: one live complaint per person per machine
        raise ServiceError(f'You already reported this machine ({already.complaint_id}) and it is still being handled. Track it under My reports.', 409)
    photo_bytes = None
    if photo is not None:
        photo.seek(0)
        photo_bytes = photo.read()
        photo.seek(0)
    if category not in dict(COMPLAINT_CATEGORIES):
        raise ServiceError('Choose what kind of problem it is.')
    suggestion, quality = triage_fault(description, equipment, photo_bytes)
    with transaction.atomic():
        complaint = Complaint.objects.create(equipment=equipment, reporter=user, reporter_role=user.role, description=description, category=category,
                                             urgency_note=(urgency_note or '')[:200], safety_concern=safety_concern, photo=photo, video=video)
        fault = FaultReport.objects.create(
            equipment=equipment, complaint=complaint, description=description, source=FaultReport.Source.COMPLAINT,
            ai_category=suggestion['category'], ai_priority=suggestion['priority'],
            ai_confidence=suggestion['confidence'], ai_reasoning=suggestion['reasoning'], ai_possible_causes=suggestion['possible_causes'],
            ai_safety_note=suggestion['safety_note'], ai_source=suggestion['source'], image_quality=quality)
        add_history(equipment, 'complaint', f'{complaint.complaint_id}: {user.get_role_display()} {user.full_name} reported ({complaint.get_category_display()}): {description}', performed_by=user)
        equipment.refresh_from_db(fields=['status'])   # a caller may hold a stale instance
        if equipment.status in AVAILABLE_STATUSES:   # QR workflow: Available -> Complaint Received
            equipment_services.change_status(equipment, 'complaint_received', user, reason=f'{complaint.complaint_id} received',
                                             source=EquipmentStatusHistory.Source.COMPLAINT, request=request)
    audit(user, 'complaint.submitted', complaint, request, equipment=equipment.code, ai_source=suggestion['source'], complaint_id=complaint.complaint_id)
    urgent = safety_concern or fault.ai_priority in ('high', 'critical')
    notify_roles([Role.MAINTENANCE, Role.ADMIN], f'{"URGENT: " if urgent else ""}Complaint {complaint.complaint_id} on {equipment.name}',
                 f'{user.full_name} reported a problem with {equipment.name} ({equipment.code}): {complaint.get_category_display()}. Suggested: {fault.get_ai_category_display()}, '
                 f'{fault.get_ai_priority_display()} priority. Staff must confirm.', 'complaint', f'/maintenance/faults/{fault.pk}')
    notify(user, f'Complaint {complaint.complaint_id} received', f'We have your report about {equipment.name}. Maintenance will inspect it and you will be told what happens.', 'complaint', '/client/reports')
    return complaint, fault


def review_fault(user, fault, decision, category=None, priority=None, notes='', request=None):
    """Staff confirm, modify or reject the AI suggestion. Nothing downstream happens until this is done."""
    if fault.confirmation_status != FaultReport.Confirmation.PENDING:
        raise ServiceError('This fault has already been reviewed.')
    if decision not in ('confirm', 'modify', 'reject'):
        raise ServiceError('Decision must be confirm, modify or reject.')
    if decision == 'reject' and not notes.strip():
        raise ServiceError('Please say why the report is rejected. The reporter is told.')
    if decision == 'modify' and not (category or priority):
        raise ServiceError('Choose the category or priority you want to change.')
    fault.confirmation_status = {'confirm': 'confirmed', 'modify': 'modified', 'reject': 'rejected'}[decision]
    if decision != 'reject':
        fault.confirmed_category = category or fault.ai_category
        fault.confirmed_priority = priority or fault.ai_priority
    fault.confirmed_by, fault.confirmed_at, fault.staff_notes = user, timezone.now(), notes
    fault.save()
    complaint = fault.complaint
    word = {'confirm': 'confirmed', 'modify': 'confirmed with changes', 'reject': 'rejected'}[decision]
    add_history(fault.equipment, 'fault', f'Staff {word} the fault: {fault.final_category if decision != "reject" else "no fault found"}. {notes}', performed_by=user)
    audit(user, f'fault.{decision}', fault, request, ai_category=fault.ai_category, final=fault.final_category if decision != 'reject' else None)
    if complaint:
        complaint.status = Complaint.Status.DISMISSED if decision == 'reject' else Complaint.Status.IN_REVIEW
        complaint.resolution_note = notes[:300] if decision == 'reject' else ''
        complaint.save()
        if decision == 'reject':
            _release_complaint_hold(fault.equipment, user, request)
        if complaint.reporter:
            msg = (f'Staff inspected {fault.equipment.name} and found no fault that needs work. {notes}' if decision == 'reject'
                   else f'Maintenance confirmed the problem with {fault.equipment.name} and is arranging the work.')
            notify(complaint.reporter, 'Update on your complaint', msg, 'complaint')
    return fault


def _release_complaint_hold(equipment, user, request=None):
    """A machine sits in Complaint Received or Under Inspection only while a complaint needs a decision. If none is left, it goes back to Available."""
    equipment.refresh_from_db(fields=['status'])
    if equipment.status not in ('complaint_received', 'under_inspection'):
        return
    if equipment.complaints.filter(status__in=('open', 'in_review')).exists() or equipment.tasks.filter(status__in=T.OPEN_STATES).exists():
        return
    equipment_services.change_status(equipment, 'operational', user, reason='No open complaint is left', source=EquipmentStatusHistory.Source.COMPLAINT, request=request)


def accept_complaint(user, fault, request=None):
    """Maintenance takes ownership of a complaint (QR workflow step 5): who accepted it and when is recorded, the machine moves to Under Inspection."""
    complaint = fault.complaint
    if complaint is None:
        raise ServiceError('Only a member complaint can be accepted. Risk alerts become inspection tasks.')
    if complaint.accepted_at:
        raise ServiceError('This complaint has already been accepted.')
    if complaint.status in (Complaint.Status.RESOLVED, Complaint.Status.DISMISSED):
        raise ServiceError('This complaint is already closed.')
    complaint.accepted_by, complaint.accepted_at, complaint.status = user, timezone.now(), Complaint.Status.IN_REVIEW
    complaint.save()
    eq = fault.equipment
    eq.refresh_from_db(fields=['status'])
    if eq.status in ('complaint_received', 'operational', 'repaired', 'maintenance_required'):
        equipment_services.change_status(eq, 'under_inspection', user, reason=f'{complaint.complaint_id} accepted for inspection', source=EquipmentStatusHistory.Source.COMPLAINT, request=request)
    add_history(eq, 'complaint', f'{complaint.complaint_id} accepted by {user.full_name}', performed_by=user)
    audit(user, 'complaint.accepted', complaint, request, complaint_id=complaint.complaint_id)
    if complaint.reporter:
        notify(complaint.reporter, f'{complaint.complaint_id} is being inspected', f'{user.full_name} from maintenance has taken your report about {eq.name}.', 'complaint', '/client/reports')
    return fault


def inspect_fault(user, fault, findings, damage_type='', severity='moderate', safe_to_use=True, priority=None, eta_at=None, photo=None, request=None):
    """Record what maintenance found (QR workflow step 5): findings, damage, severity, a safety call, priority and an ETA.
    An unsafe machine is marked Unavailable right away and trainers and members are told."""
    from apps.equipment.constants import SEVERITIES
    if len((findings or '').strip()) < 5:
        raise ServiceError('Write what you found. It goes into the machine history.')
    if severity not in dict(SEVERITIES):
        raise ServiceError('Choose how severe the damage is.')
    if fault.confirmation_status == FaultReport.Confirmation.REJECTED:
        raise ServiceError('This report was rejected, so there is nothing to inspect.')
    eq = fault.equipment
    result = 'fail' if not safe_to_use or severity in ('major', 'critical') else ('attention' if severity == 'moderate' else 'pass')
    new_status = None
    eq.refresh_from_db(fields=['status'])
    if not safe_to_use and eq.status not in ('unavailable', 'under_repair', 'awaiting_parts', 'verification_pending', RETIRED):
        new_status = 'unavailable'
    elif eq.status in ('complaint_received', 'operational', 'repaired'):
        new_status = 'under_inspection'
    insp = equipment_services.record_inspection(eq, user, result, [], findings.strip(), new_status=new_status, request=request)
    insp.fault_report, insp.damage_type, insp.severity, insp.safe_to_use = fault, (damage_type or '')[:80], severity, bool(safe_to_use)
    if photo is not None:
        insp.photo = photo
    insp.save()
    if priority:
        fault.confirmed_priority = priority
    if eta_at:
        fault.eta_at = eta_at
    fault.save()
    if eta_at:
        _announce_eta(fault.equipment, fault, eta_at, user)
    return insp


def _announce_eta(equipment, fault, eta_at, user):
    when = timezone.localtime(eta_at).strftime('%d %b, %I:%M %p')
    complaint = getattr(fault, 'complaint', None)
    recipients = []
    if complaint and complaint.reporter:
        recipients.append(complaint.reporter)
    from apps.accounts.models import User
    recipients += list(User.objects.filter(role__in=[Role.ADMIN, Role.TRAINER], is_active=True))
    notify(recipients, f'{equipment.name}: repair estimate {when}', f'{equipment.name} is expected back by {when}. This is an estimate and can change.', 'equipment',
           '/maintenance/equipment')


def set_eta(user, task, eta_at, request=None):
    if not _can_work_on(user, task):
        raise ServiceError('This task belongs to another technician.', 403)
    if task.status in (T.Status.COMPLETED, T.Status.CANCELLED):
        raise ServiceError('This task is already closed.')
    if eta_at <= timezone.now():
        raise ServiceError('The estimate must be in the future.')
    task.eta_at = eta_at
    task.save(update_fields=['eta_at', 'updated_at'])
    if task.fault_report_id:
        task.fault_report.eta_at = eta_at
        task.fault_report.save(update_fields=['eta_at', 'updated_at'])
    add_history(task.equipment, 'task', f'Repair estimate set to {timezone.localtime(eta_at):%d %b %H:%M}', performed_by=user, task=task)
    audit(user, 'task.eta_set', task, request, eta=eta_at.isoformat())
    _announce_eta(task.equipment, task.fault_report, eta_at, user) if task.fault_report_id else None
    return task


def create_risk_inspection_task(equipment, assessment):
    """A High risk score opens an inspection task. It never changes the machine's status by itself."""
    if equipment.status == RETIRED or equipment.tasks.filter(task_type='inspection', status__in=T.OPEN_STATES).exists():
        return None
    top = ', '.join(f['name'] for f in assessment.factors[:3])
    task = T.objects.create(equipment=equipment, title=f'Inspect {equipment.name}: high risk score', task_type='inspection', priority='high',
                            description=f'Risk score {assessment.score}/100 from rules-v1. Main factors: {top}. This is a prompt to look at the machine, not a diagnosis.',
                            due_date=today() + timedelta(days=3), status=T.Status.OPEN)
    add_history(equipment, 'risk', f'Risk alert: score {assessment.score}/100. {top}', task=task)
    return task


# ---------- tasks ------------------------------------------------------------------------------------------------------

def create_task(user, equipment, title, task_type='repair', priority='medium', description='', fault=None, due_date=None,
                assigned_to=None, estimated_cost=0, request=None):
    if equipment.status == RETIRED:
        raise ServiceError('Retired equipment cannot receive new tasks.')
    if fault is not None and fault.confirmation_status in ('pending', 'rejected'):
        raise ServiceError('Confirm or modify the fault report before creating a task from it.')
    task = T.objects.create(equipment=equipment, fault_report=fault, title=title, task_type=task_type, priority=priority, description=description,
                            due_date=due_date, estimated_cost=estimated_cost, created_by=user, status=T.Status.OPEN)
    add_history(equipment, 'task', f'Task created: {title}', performed_by=user, task=task)
    audit(user, 'task.created', task, request, equipment=equipment.code, priority=priority)
    if assigned_to:
        assign_task(user, task, assigned_to, request)
    else:
        notify_roles([Role.MAINTENANCE], f'New {priority} task', f'{title} on {equipment.name}. Open it to claim.', 'maintenance', f'/maintenance/tasks/{task.pk}')
    return task


def _can_work_on(user, task):
    if user.role == Role.ADMIN:
        return True
    staff = getattr(user, 'maintenance_profile', None)
    return bool(staff and (task.assigned_to_id in (None, staff.pk)))


def assign_task(user, task, staff, request=None):
    if user.role == Role.MAINTENANCE and staff.user_id != user.pk:
        raise ServiceError('Technicians can claim a task for themselves. Only an admin can assign it to someone else.')
    if task.status in (T.Status.COMPLETED, T.Status.CANCELLED):
        raise ServiceError('This task is already closed.')
    if user.role == Role.MAINTENANCE and task.assigned_to_id not in (None, staff.pk):
        raise ServiceError('This task is already assigned to another technician.')
    task.assigned_to = staff
    if task.status == T.Status.OPEN:
        task.status = T.Status.ASSIGNED
    task.save()
    add_history(task.equipment, 'task', f'Task assigned to {staff.user.full_name}', performed_by=user, task=task)
    audit(user, 'task.assigned', task, request, to=staff.user.email)
    if staff.user_id != user.pk:
        notify(staff.user, 'Task assigned to you', f'{task.title} on {task.equipment.name} ({task.get_priority_display()} priority).', 'maintenance', f'/maintenance/tasks/{task.pk}')
    return task


def start_task(user, task, request=None):
    if not _can_work_on(user, task):
        raise ServiceError('This task belongs to another technician.', 403)
    if task.status not in (T.Status.OPEN, T.Status.ASSIGNED, T.Status.AWAITING_PARTS):
        raise ServiceError('This task cannot be started from its current state.')
    if task.assigned_to_id is None and user.role == Role.MAINTENANCE:
        task.assigned_to = user.maintenance_profile
    task.status = T.Status.IN_PROGRESS
    task.started_at = task.started_at or timezone.now()
    task.save()
    eq = task.equipment
    eq.refresh_from_db(fields=['status'])
    target = 'under_repair' if task.task_type in ('repair', 'replacement') else 'under_inspection'
    if eq.status != target and eq.status != RETIRED and not (eq.status == 'under_repair' and target == 'under_inspection'):
        equipment_services.change_status(eq, target, user, reason=f'Work started: {task.title}', source=EquipmentStatusHistory.Source.REPAIR, request=request)
    add_history(eq, 'task', f'Work started: {task.title}', performed_by=user, task=task)
    audit(user, 'task.started', task, request)
    return task


def set_awaiting_parts(user, task, note='', request=None):
    if not _can_work_on(user, task):
        raise ServiceError('This task belongs to another technician.', 403)
    if task.status != T.Status.IN_PROGRESS:
        raise ServiceError('Only work in progress can be put on hold for parts.')
    task.status = T.Status.AWAITING_PARTS
    task.save()
    eq = task.equipment
    eq.refresh_from_db(fields=['status'])
    if eq.status != 'awaiting_parts' and eq.status != RETIRED and task.task_type in ('repair', 'replacement'):
        equipment_services.change_status(eq, 'awaiting_parts', user, reason=f'Waiting for spare parts. {note}'.strip(), source=EquipmentStatusHistory.Source.REPAIR, request=request)
    add_history(task.equipment, 'task', f'Waiting for parts. {note}', performed_by=user, task=task)
    return task


def use_part(user, task, part, quantity, request=None):
    if not _can_work_on(user, task):
        raise ServiceError('This task belongs to another technician.', 403)
    if task.status in (T.Status.COMPLETED, T.Status.CANCELLED):
        raise ServiceError('This task is closed.')
    with transaction.atomic():
        part = SparePart.objects.select_for_update().get(pk=part.pk)
        if part.quantity < quantity:
            raise ServiceError(f'Only {part.quantity} of {part.name} in stock.')
        part.quantity -= quantity
        part.save(update_fields=['quantity', 'updated_at'])
        use = SparePartUsage.objects.create(task=task, part=part, quantity=quantity, unit_cost=part.unit_cost)
        task.actual_cost = (task.actual_cost or 0) + part.unit_cost * quantity
        task.save(update_fields=['actual_cost', 'updated_at'])
    add_history(task.equipment, 'part', f'Used {quantity} x {part.name}', performed_by=user, task=task, cost=part.unit_cost * quantity)
    audit(user, 'task.part_used', task, request, part=part.sku, quantity=quantity)
    if part.is_low:
        notify_roles([Role.ADMIN, Role.MAINTENANCE], 'Spare part running low', f'{part.name} is down to {part.quantity} (reorder level {part.reorder_level}).',
                     'maintenance', '/maintenance/parts', dedupe_key=f'low-stock-{part.pk}-{part.quantity}')
    return use


def _others_still_working(task):
    return task.equipment.tasks.exclude(pk=task.pk).filter(status__in=(T.Status.IN_PROGRESS, T.Status.AWAITING_PARTS, T.Status.AWAITING_APPROVAL, T.Status.AWAITING_VERIFICATION)).exists()


def _restore_equipment(task, user, request, source=EquipmentStatusHistory.Source.REPAIR):
    eq = task.equipment
    eq.refresh_from_db(fields=['status'])   # the instance on the task may predate status changes made by start_task
    if eq.status in AVAILABLE_STATUSES or eq.status == RETIRED or _others_still_working(task):
        return
    target = 'repaired' if task.task_type in ('repair', 'replacement') else 'operational'
    equipment_services.change_status(eq, target, user, reason=f'Task completed: {task.title}', source=source, request=request)


def _close_complaints(task, user):
    fault = task.fault_report
    if not fault or fault.tasks.exclude(pk=task.pk).exclude(status__in=(T.Status.COMPLETED, T.Status.CANCELLED)).exists():
        return
    c = getattr(fault, 'complaint', None)
    if c and c.status != Complaint.Status.RESOLVED:
        c.status, c.resolution_note = Complaint.Status.RESOLVED, task.resolution_notes[:300]
        c.save()
        if c.reporter:
            notify(c.reporter, f'{c.complaint_id} is resolved', f'{task.equipment.name} has been repaired and verified. Thank you for reporting it.', 'complaint', '/client/reports')


def complete_task(user, task, resolution_notes, actual_cost=None, request=None, evidence=None):
    if not _can_work_on(user, task):
        raise ServiceError('This task belongs to another technician.', 403)
    if task.status not in (T.Status.IN_PROGRESS, T.Status.AWAITING_PARTS):
        raise ServiceError('Start the task before completing it.')
    if len((resolution_notes or '').strip()) < 5:
        raise ServiceError('Add a short note about what was done. It goes into the machine history.')
    if actual_cost is not None:
        task.actual_cost = Decimal(str(actual_cost))
    task.resolution_notes = resolution_notes.strip()
    task.completed_by = user
    if evidence is not None:
        task.completion_evidence = evidence
    needs_approval = task.task_type in ('repair', 'replacement') and task.actual_cost > repair_threshold()
    if needs_approval:
        task.status, task.approval_status = T.Status.AWAITING_APPROVAL, T.Approval.PENDING
        task.save()
        add_history(task.equipment, 'repair', f'Repair finished, cost ₹{task.actual_cost} is above the approval limit. Waiting for admin. {task.resolution_notes}', performed_by=user, task=task)
        notify_roles([Role.ADMIN], 'Repair needs your approval', f'{task.title} on {task.equipment.name} cost ₹{task.actual_cost}. The machine stays out of service until you approve.',
                     'maintenance', f'/admin/approvals', dedupe_key=f'approval-{task.pk}')
        audit(user, 'task.submitted_for_approval', task, request, cost=str(task.actual_cost))
        return task
    return _finish(user, task, request)


def verification_required(task):
    return bool(get_setting('require_repair_verification', True)) and task.task_type in ('repair', 'replacement')


def can_verify(user, task):
    """Admins verify by default. A technician may verify only if the gym allows it, and never their own work."""
    if task.completed_by_id == user.pk:
        return False
    if user.role == Role.ADMIN:
        return True
    staff = getattr(user, 'maintenance_profile', None)
    return bool(user.role == Role.MAINTENANCE and get_setting('maintenance_can_verify', False) and staff and task.assigned_to_id != staff.pk)


def _finish(user, task, request):
    if verification_required(task):
        task.status = T.Status.AWAITING_VERIFICATION
        task.save()
        eq = task.equipment
        eq.refresh_from_db(fields=['status'])
        if eq.status != RETIRED and eq.status != 'verification_pending':
            equipment_services.change_status(eq, 'verification_pending', user, reason=f'Repair finished: {task.title}. Waiting for safety verification',
                                             source=EquipmentStatusHistory.Source.REPAIR, request=request)
        add_history(eq, 'repair', f'Repair completed, verification pending: {task.title}. {task.resolution_notes}', performed_by=user, task=task, cost=task.actual_cost)
        audit(user, 'task.verification_requested', task, request, cost=str(task.actual_cost))
        notify_roles([Role.ADMIN] + ([Role.MAINTENANCE] if get_setting('maintenance_can_verify', False) else []), 'Repair needs safety verification',
                     f'{task.title} on {eq.name} is finished. The machine stays out of service until someone other than the technician verifies it.',
                     'maintenance', f'/maintenance/tasks/{task.pk}', dedupe_key=f'verify-{task.pk}-{task.updated_at:%H%M%S}')
        return task
    return _complete(user, task, request)


def verify_repair(user, task, outcome, notes='', safety_confirmed=False, request=None):
    if task.status != T.Status.AWAITING_VERIFICATION:
        raise ServiceError('This task is not waiting for verification.')
    if not can_verify(user, task):
        raise ServiceError('You cannot verify this repair. It must be someone other than the person who did the work, with verification rights.', 403)
    if outcome not in ('passed', 'failed'):
        raise ServiceError('Outcome must be passed or failed.')
    if outcome == 'passed' and not safety_confirmed:
        raise ServiceError('Confirm that you tested the machine and it is safe to use.')
    if outcome == 'failed' and not (notes or '').strip():
        raise ServiceError('Say what failed. The technician sees it and the machine stays out of service.')
    eq = task.equipment
    RepairVerification.objects.create(task=task, equipment=eq, verifier=user, outcome=outcome, safety_confirmed=bool(safety_confirmed), notes=(notes or '').strip())
    if outcome == 'passed':
        add_history(eq, 'repair', f'Verified by {user.full_name}: safe to use. {notes}'.strip(), performed_by=user, task=task)
        audit(user, 'task.verified', task, request, outcome=outcome)
        _complete(user, task, request, verified=True)
    else:
        task.status = T.Status.IN_PROGRESS
        task.save()
        eq.refresh_from_db(fields=['status'])
        if eq.status != 'under_repair' and eq.status != RETIRED:
            equipment_services.change_status(eq, 'under_repair', user, reason=f'Verification failed: {notes}'[:300], source=EquipmentStatusHistory.Source.VERIFICATION, request=request)
        add_history(eq, 'repair', f'Verification failed by {user.full_name}, returned for rework: {notes}', performed_by=user, task=task)
        audit(user, 'task.verification_failed', task, request, notes=notes)
        if task.assigned_to:
            notify(task.assigned_to.user, 'Repair failed verification', f'{task.title}: {notes}. The machine stays out of service.', 'maintenance', f'/maintenance/tasks/{task.pk}')
    return task


def _complete(user, task, request, verified=False):
    task.status, task.completed_at = T.Status.COMPLETED, timezone.now()
    task.save()
    add_history(task.equipment, 'preventive' if task.task_type == 'preventive' else 'repair', f'Completed: {task.title}. {task.resolution_notes}',
                performed_by=user, task=task, cost=task.actual_cost)
    audit(user, 'task.completed', task, request, cost=str(task.actual_cost))
    _restore_equipment(task, user, request, EquipmentStatusHistory.Source.VERIFICATION if verified else EquipmentStatusHistory.Source.REPAIR)
    _close_complaints(task, user)
    if task.schedule_id:
        s = task.schedule
        s.last_done, s.next_due = today(), today() + timedelta(days=s.interval_days)
        s.save()
    return task


def decide_approval(admin_user, task, approve, note='', request=None):
    if task.status != T.Status.AWAITING_APPROVAL:
        raise ServiceError('This task is not waiting for approval.')
    task.approved_by, task.approval_note = admin_user, note[:300]
    if approve:
        task.approval_status = T.Approval.APPROVED
        add_history(task.equipment, 'approval', f'Admin approved the repair (₹{task.actual_cost}). {note}', performed_by=admin_user, task=task)
        audit(admin_user, 'task.approved', task, request, cost=str(task.actual_cost))
        _finish(admin_user, task, request)
    else:
        if not note.strip():
            raise ServiceError('Please explain what needs to be redone.')
        task.approval_status, task.status = T.Approval.REJECTED, T.Status.IN_PROGRESS
        task.save()
        add_history(task.equipment, 'approval', f'Admin sent the repair back. {note}', performed_by=admin_user, task=task)
        audit(admin_user, 'task.approval_rejected', task, request, note=note)
    if task.assigned_to:
        notify(task.assigned_to.user, 'Repair approval decision', f'{task.title}: {"approved" if approve else "sent back. " + note}', 'maintenance', f'/maintenance/tasks/{task.pk}')
    return task


def cancel_task(user, task, reason, request=None):
    if not _can_work_on(user, task):
        raise ServiceError('This task belongs to another technician.', 403)
    if task.status in (T.Status.COMPLETED, T.Status.CANCELLED):
        raise ServiceError('This task is already closed.')
    if not reason.strip():
        raise ServiceError('Say why the task is cancelled.')
    was_active = task.status in (T.Status.IN_PROGRESS, T.Status.AWAITING_PARTS, T.Status.AWAITING_APPROVAL, T.Status.AWAITING_VERIFICATION)
    task.status, task.resolution_notes = T.Status.CANCELLED, reason
    task.save()
    add_history(task.equipment, 'task', f'Task cancelled: {reason}', performed_by=user, task=task)
    audit(user, 'task.cancelled', task, request, reason=reason)
    if was_active:
        _restore_equipment(task, user, request)
    return task


# ---------- preventive schedules -------------------------------------------------------------------------------------

def generate_due_tasks(horizon_days=0):
    """Create a preventive task for every active schedule that is due and has no open task. Idempotent."""
    made = []
    cutoff = today() + timedelta(days=horizon_days)
    for s in PreventiveSchedule.objects.filter(is_active=True, next_due__lte=cutoff).select_related('equipment', 'assigned_to'):
        if s.equipment.status == RETIRED or s.tasks.filter(status__in=T.OPEN_STATES).exists():
            continue
        task = T.objects.create(equipment=s.equipment, schedule=s, title=s.title, task_type='preventive', priority='medium',
                                due_date=s.next_due, assigned_to=s.assigned_to, status=T.Status.ASSIGNED if s.assigned_to else T.Status.OPEN)
        add_history(s.equipment, 'task', f'Preventive task created: {s.title}', task=task)
        notify_roles([Role.MAINTENANCE], 'Preventive service due', f'{s.title} on {s.equipment.name} is due {s.next_due:%d %b}.', 'maintenance', f'/maintenance/tasks/{task.pk}',
                     dedupe_key=f'preventive-{s.pk}-{s.next_due}')
        made.append(task)
    return made
