/** One place that decides which colour each state gets: green = fine, orange = needs attention, red = out of use, blue = in progress. */
export const EQUIPMENT_STATUS = {
  operational: { label: 'Available', tone: 'green' },
  repaired: { label: 'Available (repaired)', tone: 'green' },
  maintenance_required: { label: 'Maintenance required', tone: 'orange' },
  complaint_received: { label: 'Complaint received', tone: 'orange' },
  under_inspection: { label: 'Under inspection', tone: 'blue' },
  under_repair: { label: 'Under repair', tone: 'red' },
  awaiting_parts: { label: 'Waiting for spare parts', tone: 'red' },
  verification_pending: { label: 'Repaired, verification pending', tone: 'purple' },
  unavailable: { label: 'Unavailable', tone: 'red' },
  retired: { label: 'Retired', tone: 'gray' },
};
export const equipmentStatusOptions = Object.entries(EQUIPMENT_STATUS).map(([value, v]) => ({ value, label: v.label }));

export const TASK_STATUS = {
  open: ['Open', 'blue'], assigned: ['Assigned', 'blue'], in_progress: ['In progress', 'orange'], on_hold: ['On hold', 'gray'], awaiting_parts: ['Awaiting parts', 'orange'],
  awaiting_approval: ['Awaiting approval', 'purple'], awaiting_verification: ['Verification pending', 'purple'], completed: ['Completed', 'green'], cancelled: ['Cancelled', 'gray'],
};
export const PRIORITY = { low: 'gray', medium: 'blue', high: 'orange', critical: 'red' };
export const RISK = { low: 'green', medium: 'orange', high: 'red' };
export const PAYMENT_STATUS = { paid: 'green', created: 'blue', pending: 'blue', failed: 'red', refunded: 'orange', cancelled: 'gray' };
export const MEMBERSHIP_STATE = { active: ['Active', 'green'], expiring: ['Expiring soon', 'orange'], expired: ['Expired', 'red'], cancelled: ['Cancelled', 'gray'], none: ['No membership', 'gray'] };
/** Hex colours for status charts. Same meaning as the badges: green in service, amber needs attention, purple awaiting verification, red out of use. */
export const STATUS_HEX = { operational: '#22c55e', repaired: '#4ade80', under_inspection: '#c3f400', complaint_received: '#fbbf24', maintenance_required: '#f59e0b', under_repair: '#ef4444', awaiting_parts: '#fb923c', verification_pending: '#a78bfa', unavailable: '#f87171', retired: '#6a6a6a' };
export const FAULT_CATEGORIES = [['mechanical', 'Mechanical fault'], ['electrical', 'Electrical fault'], ['belt_motor', 'Belt or motor'], ['display_console', 'Display or console'], ['noise_vibration', 'Abnormal noise or vibration'], ['wear_and_tear', 'Wear and tear'], ['cable_pulley', 'Cable, chain or pulley'], ['structural_safety', 'Structural or safety hazard'], ['calibration', 'Calibration or software'], ['cosmetic', 'Cosmetic damage'], ['unknown', 'Unclear, needs inspection']].map(([value, label]) => ({ value, label }));
export const PRIORITY_OPTIONS = ['low', 'medium', 'high', 'critical'].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }));
export const TASK_TYPES = [['repair', 'Repair'], ['inspection', 'Inspection'], ['preventive', 'Preventive service'], ['replacement', 'Part replacement']].map(([value, label]) => ({ value, label }));
export const TASK_STATUS_OPTIONS = Object.entries(TASK_STATUS).map(([value, v]) => ({ value, label: v[0] }));
export const COMPLAINT_CATEGORIES = [['not_operating', 'Machine not operating'], ['electrical', 'Electrical issue'], ['belt_chain', 'Belt or chain issue'], ['noise', 'Unusual noise'], ['loose_part', 'Loose or broken part'], ['display', 'Display or console'], ['safety', 'Safety hazard'], ['other', 'Other']].map(([value, label]) => ({ value, label }));
export const SEVERITY_OPTIONS = [['minor', 'Minor'], ['moderate', 'Moderate'], ['major', 'Major'], ['critical', 'Critical']].map(([value, label]) => ({ value, label }));
