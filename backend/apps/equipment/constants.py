"""Shared vocabulary for equipment, exercises and maintenance."""

EQUIPMENT_TYPES = [
    ('treadmill', 'Treadmill'), ('elliptical', 'Elliptical trainer'), ('stationary_bike', 'Stationary bike'), ('rowing_machine', 'Rowing machine'),
    ('bench_press', 'Bench press'), ('incline_bench', 'Incline bench'), ('squat_rack', 'Squat rack'), ('smith_machine', 'Smith machine'),
    ('leg_press', 'Leg press'), ('leg_extension', 'Leg extension'), ('leg_curl', 'Leg curl'), ('lat_pulldown', 'Lat pulldown'),
    ('seated_row', 'Seated row machine'), ('chest_press', 'Chest press machine'), ('shoulder_press', 'Shoulder press machine'),
    ('cable_machine', 'Cable machine'), ('pec_deck', 'Pec deck'), ('dumbbells', 'Dumbbells'), ('barbell', 'Barbell and plates'),
    ('kettlebell', 'Kettlebells'), ('pull_up_bar', 'Pull-up bar'), ('dip_station', 'Dip station'), ('battle_ropes', 'Battle ropes'),
    ('medicine_ball', 'Medicine ball'), ('other', 'Other'),
]
EQUIPMENT_TYPE_SLUGS = [s for s, _ in EQUIPMENT_TYPES]
EXERCISE_EQUIPMENT_CHOICES = [('bodyweight', 'Bodyweight (no equipment)'), *EQUIPMENT_TYPES]

OPERATIONAL, UNDER_INSPECTION, MAINTENANCE_REQUIRED, UNDER_REPAIR, UNAVAILABLE, REPAIRED, RETIRED = (
    'operational', 'under_inspection', 'maintenance_required', 'under_repair', 'unavailable', 'repaired', 'retired')
COMPLAINT_RECEIVED, AWAITING_PARTS, VERIFICATION_PENDING = 'complaint_received', 'awaiting_parts', 'verification_pending'

# Lifecycle from the QR workflow: Available -> Complaint Received -> Under Inspection -> Under Repair -> Waiting for Spare Parts
# -> Repair Completed, Verification Pending -> Available (only after an authorised verification).
STATUS_CHOICES = [
    (OPERATIONAL, 'Available'), (COMPLAINT_RECEIVED, 'Complaint Received'), (UNDER_INSPECTION, 'Under Inspection'), (MAINTENANCE_REQUIRED, 'Maintenance Required'),
    (UNDER_REPAIR, 'Under Repair'), (AWAITING_PARTS, 'Waiting for Spare Parts'), (VERIFICATION_PENDING, 'Repair Completed - Verification Pending'),
    (UNAVAILABLE, 'Unavailable'), (REPAIRED, 'Available (repaired)'), (RETIRED, 'Retired'),
]
STATUS_LABELS = dict(STATUS_CHOICES)

# How a status reads to a client standing in front of the machine.
AVAILABLE_STATUSES = {OPERATIONAL, REPAIRED}
LIMITED_STATUSES = {MAINTENANCE_REQUIRED, COMPLAINT_RECEIVED}                       # usable, but staff have flagged it
UNAVAILABLE_STATUSES = {UNDER_INSPECTION, UNDER_REPAIR, AWAITING_PARTS, VERIFICATION_PENDING, UNAVAILABLE, RETIRED}


def availability(status):
    if status in AVAILABLE_STATUSES:
        return 'available'
    if status in LIMITED_STATUSES:
        return 'limited'
    return 'unavailable'


FAULT_CATEGORIES = [
    ('mechanical', 'Mechanical fault'), ('electrical', 'Electrical fault'), ('belt_motor', 'Belt or motor'),
    ('display_console', 'Display or console'), ('noise_vibration', 'Abnormal noise or vibration'), ('wear_and_tear', 'Wear and tear'),
    ('cable_pulley', 'Cable, chain or pulley'), ('structural_safety', 'Structural or safety hazard'),
    ('calibration', 'Calibration or software'), ('cosmetic', 'Cosmetic damage'), ('unknown', 'Unclear, needs inspection'),
]
COMPLAINT_CATEGORIES = [
    ('not_operating', 'Machine not operating'), ('electrical', 'Electrical issue'), ('belt_chain', 'Belt or chain issue'), ('noise', 'Unusual noise'),
    ('loose_part', 'Loose or broken part'), ('display', 'Display or console'), ('safety', 'Safety hazard'), ('other', 'Other'),
]
SEVERITIES = [('minor', 'Minor'), ('moderate', 'Moderate'), ('major', 'Major'), ('critical', 'Critical')]
PRIORITIES = [('low', 'Low'), ('medium', 'Medium'), ('high', 'High'), ('critical', 'Critical')]
PRIORITY_RANK = {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}
