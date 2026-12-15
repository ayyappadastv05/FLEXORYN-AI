import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import ClientProfile, MaintenanceStaff, Role, TrainerProfile, User

PASSWORD = 'Str0ng!Passw0rd'


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _otp_defaults(settings):
    settings.DEMO_MODE = False
    settings.OTP_RESEND_SECONDS = 30
    settings.ALLOW_PASSWORD_REGISTER = False


@pytest.fixture
def sent(monkeypatch):
    """Collects every code the server tries to send, instead of printing or mailing it."""
    box = []
    monkeypatch.setattr('apps.accounts.otp.otp_delivery.send_email', lambda dest, code, purpose: box.append({'channel': 'email', 'to': dest, 'code': code, 'purpose': purpose}))
    return box


def make_user(email, role, full_name=None, **profile):
    user = User.objects.create_user(email=email, password=PASSWORD, full_name=full_name or email.split('@')[0].title(), role=role)
    if role == Role.CLIENT:
        ClientProfile.objects.create(user=user, **profile)
    elif role == Role.TRAINER:
        TrainerProfile.objects.create(user=user, **profile)
    elif role == Role.MAINTENANCE:
        MaintenanceStaff.objects.create(user=user, employee_id=profile.get('employee_id', f'MS-{user.pk}'))
    elif role == Role.ADMIN:
        user.is_staff = True
        user.save()
    return user


def client_for(user):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(user).access_token}')
    return c


@pytest.fixture
def admin_user(db):
    return make_user('admin@test.dev', Role.ADMIN, 'Asha Admin')


@pytest.fixture
def trainer_user(db):
    return make_user('trainer@test.dev', Role.TRAINER, 'Tara Trainer', specialization='Strength')


@pytest.fixture
def trainer2_user(db):
    return make_user('trainer2@test.dev', Role.TRAINER, 'Tom Trainer')


@pytest.fixture
def maint_user(db):
    return make_user('maint@test.dev', Role.MAINTENANCE, 'Mani Maintenance')


@pytest.fixture
def client_user(db, trainer_user):
    u = make_user('client@test.dev', Role.CLIENT, 'Chitra Client', goal='muscle_building', experience_level='intermediate')
    u.client_profile.assigned_trainer = trainer_user.trainer_profile
    u.client_profile.save()
    return u


@pytest.fixture
def other_client_user(db, trainer2_user):
    u = make_user('client2@test.dev', Role.CLIENT, 'Other Client')
    u.client_profile.assigned_trainer = trainer2_user.trainer_profile
    u.client_profile.save()
    return u


@pytest.fixture
def as_admin(admin_user):
    return client_for(admin_user)


@pytest.fixture
def as_trainer(trainer_user):
    return client_for(trainer_user)


@pytest.fixture
def as_trainer2(trainer2_user):
    return client_for(trainer2_user)


@pytest.fixture
def as_maint(maint_user):
    return client_for(maint_user)


@pytest.fixture
def as_client(client_user):
    return client_for(client_user)


@pytest.fixture
def anon():
    return APIClient()
