"""Named choice sets, used by drf-spectacular (ENUM_NAME_OVERRIDES) so the OpenAPI schema has readable enum names."""
from apps.accounts.models import Level, TrainerSession
from apps.equipment.constants import EQUIPMENT_TYPES, EXERCISE_EQUIPMENT_CHOICES, FAULT_CATEGORIES, PRIORITIES, STATUS_CHOICES
from apps.maintenance.models import Complaint, MaintenanceRiskAssessment, MaintenanceTask
from apps.memberships.models import Membership, Payment
from apps.workouts.models import AdaptationProposal, WorkoutPlan

LEVEL = Level.choices
EQUIPMENT_STATUS = STATUS_CHOICES
EQUIPMENT_TYPE = EQUIPMENT_TYPES
EXERCISE_EQUIPMENT_TYPE = EXERCISE_EQUIPMENT_CHOICES
FAULT_CATEGORY = FAULT_CATEGORIES
PRIORITY = PRIORITIES
RISK_LEVEL = MaintenanceRiskAssessment.Level.choices
TASK_STATUS = MaintenanceTask.Status.choices
COMPLAINT_STATUS = Complaint.Status.choices
PAYMENT_STATUS = Payment.Status.choices
MEMBERSHIP_STATUS = Membership.Status.choices
PLAN_STATUS = WorkoutPlan.Status.choices
ADAPTATION_STATUS = AdaptationProposal.Status.choices
SESSION_STATUS = TrainerSession.Status.choices
