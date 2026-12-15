"""Role-based permission classes. Every endpoint declares which roles may call it."""
from rest_framework.permissions import BasePermission

CLIENT, TRAINER, MAINTENANCE, ADMIN = 'client', 'trainer', 'maintenance', 'admin'


def role_permission(*roles, name=None):
    class _Role(BasePermission):
        message = 'Your role does not allow this action.'

        def has_permission(self, request, view):
            u = request.user
            return bool(u and u.is_authenticated and u.is_active and u.role in roles)
    _Role.__name__ = name or 'Is' + 'Or'.join(r.title() for r in roles)
    return _Role


IsClient = role_permission(CLIENT)
IsTrainer = role_permission(TRAINER)
IsMaintenance = role_permission(MAINTENANCE)
IsAdmin = role_permission(ADMIN)
IsTrainerOrAdmin = role_permission(TRAINER, ADMIN)
IsMaintenanceOrAdmin = role_permission(MAINTENANCE, ADMIN)
IsClientOrTrainer = role_permission(CLIENT, TRAINER)
IsAnyRole = role_permission(CLIENT, TRAINER, MAINTENANCE, ADMIN)

# Served to the admin "Roles and permissions" screen so the UI always shows the real server rules.
ROLE_PERMISSIONS = [
    ('Register, view own profile, membership and payments', ['yes', '-', '-', '-']),
    ('Pay for memberships and use offers', ['yes', '-', '-', '-']),
    ('View workout plans', ['Own plans', 'Assigned clients', '-', 'All']),
    ('Create and revise workout plans', ['-', 'Assigned clients', '-', 'All']),
    ('Approve workout adaptations', ['-', 'Own clients', '-', 'All']),
    ('Log workouts, recovery and measurements', ['yes', '-', '-', '-']),
    ('See client measurements and recovery', ['Own', 'Assigned, with consent', '-', '-']),
    ('Record home workouts with the phone camera (Flexoryn Home)', ['Own', 'Summaries, if the member shares', '-', '-']),
    ('Assign home exercises', ['-', 'Assigned clients', '-', '-']),
    ('Use the AI fitness assistant', ['yes', 'yes', 'yes', 'yes']),
    ('Scan a QR code and see equipment status', ['yes', 'yes', 'yes', 'yes']),
    ('Submit an equipment complaint', ['yes', 'yes', '-', '-']),
    ('Create, edit equipment and generate QR codes', ['-', '-', 'yes', 'yes']),
    ('Change equipment status', ['-', '-', 'yes', 'yes']),
    ('Read maintenance history and risk scores', ['-', '-', 'yes', 'yes']),
    ('Confirm or reject AI fault suggestions', ['-', '-', 'yes', 'yes']),
    ('Assign and update maintenance tasks', ['-', '-', 'Assigned or unassigned', 'yes']),
    ('Approve repairs', ['-', '-', '-', 'yes']),
    ('View or change payments and memberships', ['Own', '-', '-', 'yes']),
    ('Manage users, roles and settings', ['-', '-', '-', 'yes']),
    ('Read audit logs', ['-', '-', '-', 'yes']),
]
