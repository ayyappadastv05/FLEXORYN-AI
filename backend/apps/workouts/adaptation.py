"""Autonomous Workout Adaptation, with a human in the loop.

When a machine goes out of use for long enough (statuses set by the admin) the system finds the active plans that depend on it,
ranks safe alternatives and files a PROPOSAL for the trainer. Nothing in a plan changes until the trainer approves, modifies or
rejects it. Every approved change is saved as a new plan revision and the client is told.
"""
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import LEVEL_RANK, Role
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.equipment.constants import AVAILABLE_STATUSES, LIMITED_STATUSES
from apps.equipment.models import Equipment
from apps.notifications.services import notify, notify_role

from . import plans
from .models import AdaptationItem, AdaptationProposal, Exercise, ExerciseAlternative, WorkoutExercise, WorkoutPlan

MAX_CANDIDATES = 3
MIN_SCORE = 30


def other_unit_usable(equipment):
    return Equipment.objects.filter(equipment_type=equipment.equipment_type, status__in=AVAILABLE_STATUSES | LIMITED_STATUSES).exclude(pk=equipment.pk).exists()


def affected_items(equipment):
    return (WorkoutExercise.objects.filter(plan__status=WorkoutPlan.Status.ACTIVE, exercise__equipment_type=equipment.equipment_type)
            .select_related('plan__client__user', 'plan__client__assigned_trainer__user', 'exercise'))


def rank_alternatives(item, usable_types=None):
    """Return up to three ranked alternatives for one plan item, each with the reasons behind its score."""
    client = item.plan.client
    original = item.exercise
    usable = usable_types if usable_types is not None else plans.usable_equipment_types()
    curated = {a.alternative_id: a for a in ExerciseAlternative.objects.filter(exercise=original)}
    same_day = set(item.plan.items.filter(day=item.day).exclude(pk=item.pk).values_list('exercise_id', flat=True))
    level = LEVEL_RANK[client.experience_level]
    out = []
    for ex in Exercise.objects.filter(is_active=True).exclude(pk=original.pk):
        if ex.pk in same_day or not plans.exercise_available(ex, usable) or plans.restriction_conflicts(ex, client) or LEVEL_RANK[ex.difficulty] > level:
            continue
        score, reasons = 0, []
        rel = curated.get(ex.pk)
        if rel:
            score += max(40 - 2 * rel.priority, 25)
            reasons.append(f'Curated alternative: {rel.rationale}' if rel.rationale else 'Curated alternative')
        if ex.muscle_group == original.muscle_group:
            score += 25
            reasons.append(f'Trains the same muscle group ({original.get_muscle_group_display().lower()})')
        elif original.muscle_group in (ex.secondary_muscles or []):
            score += 10
            reasons.append('Also works the same muscle group')
        elif not rel:
            continue  # unrelated movement: never suggest it
        if client.goal in ex.goal_tags:
            score += 10
            reasons.append('Fits the client goal')
        if ex.difficulty == client.experience_level:
            score += 10
            reasons.append('Matches the client level')
        elif LEVEL_RANK[ex.difficulty] < level:
            score += 5
            reasons.append('Easier than the client level, so safe')
        if ex.equipment_type == 'bodyweight':
            score += 5
            reasons.append('No machine needed')
        if score >= MIN_SCORE:
            out.append({'exercise_id': ex.pk, 'name': ex.name, 'equipment': ex.get_equipment_type_display(), 'score': min(score, 100), 'reasons': reasons})
    out.sort(key=lambda c: (-c['score'], c['name']))
    return out[:MAX_CANDIDATES]


def _trainer_users(plan):
    t = plan.client.assigned_trainer
    return [t.user] if t else []


def on_equipment_unavailable(equipment, reason=''):
    """Called by the equipment status service after a trigger status. Creates proposals, never edits plans."""
    if other_unit_usable(equipment):
        return []  # another machine of this type is free, so members can simply use that one
    usable = plans.usable_equipment_types()
    by_plan = {}
    for item in affected_items(equipment):
        by_plan.setdefault(item.plan_id, []).append(item)
    made = []
    for plan_id, items in by_plan.items():
        plan = items[0].plan
        if AdaptationProposal.objects.filter(equipment=equipment, plan=plan, status='pending').exists():
            continue
        with transaction.atomic():
            proposal = AdaptationProposal.objects.create(equipment=equipment, plan=plan, reason=f'{equipment.name} is {equipment.get_status_display()}. {reason}'.strip()[:300])
            for it in items:
                cands = rank_alternatives(it, usable)
                AdaptationItem.objects.create(proposal=proposal, plan_item=it, original_exercise=it.exercise, day=it.day, candidates=cands,
                                              suggested_exercise_id=cands[0]['exercise_id'] if cands else None)
        made.append(proposal)
        recipients = _trainer_users(plan)
        link = f'/trainer/adaptations/{proposal.pk}'
        title = f'Plan change needed: {plan.client.user.full_name}'
        msg = f'{equipment.name} is out of use and {len(items)} exercise(s) in "{plan.title}" need it. Review the suggested alternatives.'
        if recipients:
            notify(recipients, title, msg, 'adaptation', link)
        else:
            notify_role(Role.ADMIN, title + ' (no trainer assigned)', msg, 'adaptation', link)
        audit(None, 'adaptation.proposed', proposal, actor_label='system', equipment=equipment.code, plan=plan.pk, items=len(items))
    return made


def on_equipment_restored(equipment):
    """Pending proposals are no longer needed. Plans that were already changed are flagged so the trainer can revert."""
    for p in AdaptationProposal.objects.filter(equipment=equipment, status='pending'):
        p.status, p.decision_note = AdaptationProposal.Status.SUPERSEDED, 'The machine returned to service before a decision was made.'
        p.save()
    changed_plans = WorkoutPlan.objects.filter(adaptation_proposals__equipment=equipment, adaptation_proposals__status__in=['approved', 'modified'],
                                               status='active', items__original_exercise__isnull=False).distinct().select_related('client__user', 'client__assigned_trainer__user')
    for plan in changed_plans:
        for u in _trainer_users(plan):
            notify(u, f'{equipment.name} is back', f'"{plan.title}" for {plan.client.user.full_name} was adapted while it was out. You can restore the original exercises.',
                   'adaptation', f'/trainer/plans/{plan.pk}', dedupe_key=f'restore-{equipment.pk}-{plan.pk}-{equipment.status_changed_at:%Y%m%d%H%M}')


def can_decide(user, proposal):
    return plans.can_manage_plan(user, proposal.plan)


def decide(user, proposal, decision, item_decisions=None, note='', request=None):
    """decision: approve (use the top suggestions), modify (trainer picks per item) or reject (plan stays as it is)."""
    if proposal.status != AdaptationProposal.Status.PENDING:
        raise ServiceError('This proposal has already been decided.')
    if not can_decide(user, proposal):
        raise ServiceError('Only the client\'s trainer or an admin can decide this.', 403)
    if decision not in ('approve', 'modify', 'reject'):
        raise ServiceError('Decision must be approve, modify or reject.')
    plan, equipment = proposal.plan, proposal.equipment
    client = plan.client
    if decision == 'reject':
        proposal.status = AdaptationProposal.Status.REJECTED
    else:
        usable = plans.usable_equipment_types()
        wanted = {int(d['item']): d for d in (item_decisions or [])}
        if decision == 'modify' and not wanted:
            raise ServiceError('Say what you want changed for at least one exercise.')
        changes = []
        with transaction.atomic():
            for ai in proposal.items.select_related('plan_item__exercise', 'suggested_exercise', 'original_exercise'):
                d = wanted.get(ai.pk)
                if d:
                    action = d['action']
                    chosen = Exercise.objects.filter(pk=d.get('exercise'), is_active=True).first() if action == 'substitute' else None
                    if action == 'substitute' and chosen is None:
                        raise ServiceError('Choose the exercise to use as the replacement.')
                else:
                    action = 'substitute' if ai.suggested_exercise else 'keep'
                    chosen = ai.suggested_exercise
                pi = ai.plan_item
                if pi is None:
                    continue
                if action == 'substitute':
                    plans.check_exercise_for_client(chosen, client)
                    if not plans.exercise_available(chosen, usable):
                        raise ServiceError(f'{chosen.name} needs equipment that is not available right now.')
                    changes.append(f'{pi.exercise.name} → {chosen.name}')
                    pi.original_exercise = pi.original_exercise or pi.exercise
                    pi.exercise = chosen
                    pi.notes = f'Replaces {pi.original_exercise.name} while {equipment.name} is out of use'[:200]
                    pi.save()
                elif action == 'remove':
                    changes.append(f'{pi.exercise.name} removed')
                else:
                    changes.append(f'{pi.exercise.name} kept')
                ai.final_action, ai.final_exercise = action, chosen
                ai.save()
                if action == 'remove':
                    pi.delete()  # the AdaptationItem keeps its record because its link to the slot is SET_NULL
            proposal.status = AdaptationProposal.Status.APPROVED if decision == 'approve' else AdaptationProposal.Status.MODIFIED
            summary = f'{equipment.name} out of use: ' + '; '.join(changes)
            plans.bump_version(plan, user, summary)
            proposal.resulting_version = plan.version
        notify(client.user, 'Your workout plan was adjusted', f'{equipment.name} is out of use, so your trainer updated "{plan.title}": ' + '; '.join(changes) + '.', 'workout', '/client/workouts')
    proposal.decided_by, proposal.decided_at, proposal.decision_note = user, timezone.now(), (note or '')[:300]
    proposal.save()
    if decision == 'reject':
        notify(client.user, f'{equipment.name} is out of use',
               f'{equipment.name} is not available right now. Your plan "{plan.title}" has not changed, so please ask your trainer for an alternative on the day.', 'workout', '/client/workouts')
    audit(user, f'adaptation.{decision}', proposal, request, plan=plan.pk, equipment=equipment.code, version=plan.version)
    return proposal


def restore_original_exercises(user, plan, request=None):
    """Trainer action once a machine is back: put substituted exercises back where their original is usable again."""
    if not plans.can_manage_plan(user, plan):
        raise ServiceError('Only the client\'s trainer or an admin can do this.', 403)
    usable = plans.usable_equipment_types()
    restored = []
    with transaction.atomic():
        for it in plan.items.filter(original_exercise__isnull=False).select_related('original_exercise', 'exercise'):
            if plans.exercise_available(it.original_exercise, usable) and not plans.restriction_conflicts(it.original_exercise, plan.client):
                restored.append(f'{it.exercise.name} → {it.original_exercise.name}')
                it.exercise, it.original_exercise, it.notes = it.original_exercise, None, ''
                it.save()
        if not restored:
            raise ServiceError('Nothing can be restored yet. The original machines are still out of use.')
        plans.bump_version(plan, user, 'Restored original exercises: ' + '; '.join(restored))
    notify(plan.client.user, 'Your workout plan is back to normal', f'"{plan.title}": ' + '; '.join(restored) + '.', 'workout', '/client/workouts')
    audit(user, 'plan.restored_originals', plan, request, restored=restored)
    return restored
