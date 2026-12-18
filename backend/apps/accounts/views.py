from django.contrib.auth import password_validation  # noqa: F401
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import update_last_login
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.audit.services import log as audit
from apps.core.permissions import IsAdmin, IsTrainerOrAdmin

from django.conf import settings
from django.http import Http404

from . import otp
from .contact import mask, normalize_email
from .models import ClientProfile, Role, TrainerProfile, User
from .otp_delivery import is_live
from .serializers import (AdminUserSerializer, ChangePasswordSerializer, ClientDetailSerializer, DemoLoginSerializer, LoginSerializer, MeUpdateSerializer,
                          OtpRegisterDetailsSerializer, OtpRegisterVerifySerializer, OtpRequestSerializer, OtpVerifySerializer,
                          RegisterSerializer, TrainerListSerializer, UserSerializer)

_DUMMY_HASH = 'pbkdf2_sha256$1000000$dummy$4cMTqcJwPcLzXfUQ8uqB2rZCvsDy0OWf0BiIeDwP9mQ='


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    refresh['role'] = user.role
    refresh['name'] = user.full_name
    return {'access': str(refresh.access_token), 'refresh': str(refresh)}


class RegisterView(APIView):
    """Public self-registration. Always creates a client; staff accounts are created by an admin."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'register'

    def post(self, request):
        if not settings.ALLOW_PASSWORD_REGISTER:
            raise PermissionDenied('Registration needs a one-time code sent to your email. Use the Create account page.')
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        audit(user, 'auth.register', user, request)
        return Response({'user': UserSerializer(user).data, **_tokens_for(user)}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'login'

    def get_authenticate_header(self, request):
        # Without an authenticator DRF would turn AuthenticationFailed into 403; a bad login is a 401.
        return 'Bearer realm="api"'

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email = s.validated_data['email'].strip().lower()
        password = s.validated_data['password']
        portal = s.validated_data.get('portal')
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            check_password(password, _DUMMY_HASH)  # keep timing similar for unknown emails
        if user is None or not user.check_password(password):
            audit(None, 'auth.login_failed', request=request, actor_label=email)
            raise AuthenticationFailed('Email or password is incorrect.')
        if not user.is_active:
            audit(user, 'auth.login_blocked_suspended', user, request)
            raise PermissionDenied('This account is suspended. Please contact the gym administrator.')
        if portal and user.role != portal:
            audit(user, 'auth.login_wrong_portal', user, request, portal=portal)
            label = Role(user.role).label.lower()
            raise PermissionDenied(f'This is a {label} account. Open the {label} portal to sign in.')
        update_last_login(None, user)
        audit(user, 'auth.login', user, request)
        return Response({'user': UserSerializer(user).data, **_tokens_for(user)})


def _unauthorised():
    return AuthenticationFailed('That code is not correct or has expired. Ask for a new one.')


class _AnonAuthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'otp'

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'


def _sent(destination, code, resend, reveal=False):
    # live=false: no email really leaves for this request (development, or the mail server was unreachable), the screen says so.
    out = {'sent': True, 'channel': 'email', 'destination': mask(destination), 'expires_in': settings.OTP_TTL_SECONDS, 'resend_in': resend,
           'live': is_live() and not reveal}
    if settings.DEMO_MODE and code and reveal:
        out['demo_code'] = code   # demo mode only, and only when no real email carries the code, so the flow works without an inbox
    return out


class AuthConfigView(APIView):
    """What the sign-in screens may offer. No secrets, only on/off facts."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'public'

    def get(self, request):
        data = {'demo_mode': settings.DEMO_MODE, 'email_live': is_live(), 'password_login': True, 'google_client_id': settings.GOOGLE_CLIENT_ID,
                'otp': {'length': otp.LENGTH, 'ttl_seconds': settings.OTP_TTL_SECONDS, 'resend_seconds': settings.OTP_RESEND_SECONDS}}
        if settings.DEMO_MODE:
            accounts = []
            for role, email in settings.DEMO_ACCOUNTS.items():
                u = User.objects.filter(email=email, is_active=True).first()
                if u:
                    accounts.append({'role': role, 'name': u.full_name, 'email': u.email})
            data['demo_accounts'] = accounts
        return Response(data)


class OtpRequestView(_AnonAuthView):
    """Step 1 of code sign-in. The answer is the same whether or not the account exists, so this cannot be used to find out who is registered."""

    def post(self, request):
        s = OtpRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        dest = normalize_email(s.validated_data['identifier'])
        if dest is None:
            raise ValidationError({'identifier': 'Enter a valid email address.'})
        user = User.objects.filter(email__iexact=dest).first()
        if user is None or not user.is_active:
            audit(None, 'auth.otp_request_unknown', request=request, actor_label=dest)
            return Response(_sent(dest, None, settings.OTP_RESEND_SECONDS))
        rec, code, resend = otp.issue(dest, 'login')
        audit(user, 'auth.otp_requested', user, request)
        return Response(_sent(dest, code, resend, rec.reveal))


class OtpVerifyView(_AnonAuthView):
    def post(self, request):
        s = OtpVerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        dest = normalize_email(s.validated_data['identifier'])
        if dest is None:
            raise _unauthorised()
        if not otp.check(dest, 'login', s.validated_data['code']):
            audit(None, 'auth.otp_failed', request=request, actor_label=dest)
            raise _unauthorised()
        user = User.objects.filter(email__iexact=dest).first()
        if user is None:
            raise _unauthorised()
        if not user.is_active:
            audit(user, 'auth.login_blocked_suspended', user, request)
            raise PermissionDenied('This account is suspended. Please contact the gym administrator.')
        portal = s.validated_data.get('portal')
        if portal and user.role != portal:
            audit(user, 'auth.login_wrong_portal', user, request, portal=portal)
            label = Role(user.role).label.lower()
            raise PermissionDenied(f'This is a {label} account. Open the {label} portal to sign in.')
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=['email_verified'])
        update_last_login(None, user)
        audit(user, 'auth.login_otp', user, request)
        return Response({'user': UserSerializer(user).data, **_tokens_for(user)})


class OtpRegisterRequestView(_AnonAuthView):
    """Step 1 of sign-up: check the details, then email a code to the address given."""

    def post(self, request):
        s = OtpRegisterDetailsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        dest = s.validated_data['email']
        rec, code, resend = otp.issue(dest, 'register')
        return Response(_sent(dest, code, resend, rec.reveal))


class OtpRegisterView(_AnonAuthView):
    """Step 2 of sign-up: the code is right, so the account is created and signed in."""
    throttle_scope = 'register'

    def post(self, request):
        s = OtpRegisterVerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if not otp.check(d['email'], 'register', d['code']):
            audit(None, 'auth.register_otp_failed', request=request, actor_label=d['email'])
            raise _unauthorised()
        user = s.create(d)
        audit(user, 'auth.register_otp', user, request)
        return Response({'user': UserSerializer(user).data, **_tokens_for(user)}, status=status.HTTP_201_CREATED)


class GoogleLoginView(_AnonAuthView):
    """Verify a Google Identity Services ID token and issue the same JWTs as password login."""
    throttle_scope = 'login'

    def post(self, request):
        import requests
        credential = request.data.get('credential', '')
        client_id = getattr(settings, 'GOOGLE_CLIENT_ID', '')
        if not client_id:
            return Response({'detail': 'Google sign-in is not configured yet. Add GOOGLE_CLIENT_ID in Render.'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if not credential:
            raise ValidationError({'credential': 'Google credential is required.'})
        try:
            response = requests.get('https://oauth2.googleapis.com/tokeninfo',
                                    params={'id_token': credential}, timeout=8)
            response.raise_for_status()
            claims = response.json()
        except (requests.RequestException, ValueError):
            raise AuthenticationFailed('Google could not verify this sign-in. Please try again.')
        if claims.get('aud') != client_id or claims.get('email_verified') not in (True, 'true'):
            raise AuthenticationFailed('Google account verification failed.')
        email = (claims.get('email') or '').strip().lower()
        name = (claims.get('name') or claims.get('given_name') or email.split('@')[0]).strip()
        if not email:
            raise AuthenticationFailed('Google did not provide a verified email address.')
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            if not settings.ALLOW_PASSWORD_REGISTER:
                raise PermissionDenied('No Flexoryn account exists for this Google email. Please register first.')
            from django.db import transaction
            with transaction.atomic():
                user = User(email=email, full_name=name[:150], role=Role.CLIENT, email_verified=True)
                user.set_unusable_password()
                user.save()
                ClientProfile.objects.create(user=user)
        elif not user.email_verified:
            user.email_verified = True
            user.save(update_fields=['email_verified'])
        if not user.is_active:
            raise PermissionDenied('This account is suspended. Please contact the gym administrator.')
        update_last_login(None, user)
        audit(user, 'auth.google_login', user, request)
        return Response({'user': UserSerializer(user).data, **_tokens_for(user)})


class DemoLoginView(_AnonAuthView):
    """One-click sign-in as a demo account. It exists only while DEMO_MODE is on and answers 404 otherwise."""
    throttle_scope = 'login'

    def post(self, request):
        if not settings.DEMO_MODE:
            raise Http404()
        s = DemoLoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email = settings.DEMO_ACCOUNTS.get(s.validated_data['role'])
        user = User.objects.filter(email=email, is_active=True).first() if email else None
        if user is None:
            raise ValidationError({'role': 'The demo data is not loaded. Run: python manage.py seed_demo'})
        update_last_login(None, user)
        audit(user, 'auth.demo_login', user, request)
        return Response({'user': UserSerializer(user).data, **_tokens_for(user)})


class ActiveTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        try:
            refresh = RefreshToken(attrs['refresh'])
        except TokenError as exc:
            raise InvalidToken(str(exc))
        if not User.objects.filter(pk=refresh['user_id'], is_active=True).exists():
            raise InvalidToken('This account is not active.')
        return super().validate(attrs)


class RefreshView(TokenRefreshView):
    serializer_class = ActiveTokenRefreshSerializer
    authentication_classes = []
    permission_classes = [AllowAny]


class LogoutView(APIView):
    def post(self, request):
        token = request.data.get('refresh')
        if token:
            try:
                RefreshToken(token).blacklist()
            except TokenError:
                pass
        audit(request.user, 'auth.logout', request.user, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    def post(self, request):
        s = ChangePasswordSerializer(data=request.data, context={'request': request})
        s.is_valid(raise_exception=True)
        request.user.set_password(s.validated_data['new_password'])
        request.user.must_change_password = False
        request.user.save()
        audit(request.user, 'auth.password_changed', request.user, request)
        return Response({'detail': 'Password updated.'})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        s = MeUpdateSerializer(data=request.data, context={'user': request.user})
        s.is_valid(raise_exception=True)
        s.update(request.user, s.validated_data)
        audit(request.user, 'profile.updated', request.user, request)
        request.user.refresh_from_db()
        return Response(UserSerializer(request.user).data)


class UserViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """Admin user management. Users are suspended, not deleted, so history stays intact."""
    permission_classes = [IsAdmin]
    serializer_class = AdminUserSerializer
    queryset = User.objects.all().order_by('full_name')
    filterset_fields = ['role', 'is_active']
    search_fields = ['email', 'full_name']

    def perform_create(self, serializer):
        user = serializer.save()
        audit(self.request.user, 'user.created', user, self.request, role=user.role)

    def perform_update(self, serializer):
        before_active = serializer.instance.is_active
        before_role = serializer.instance.role
        user = serializer.save()
        if before_active != user.is_active:
            audit(self.request.user, 'user.suspended' if not user.is_active else 'user.activated', user, self.request)
        if before_role != user.role:
            audit(self.request.user, 'user.role_changed', user, self.request, old=before_role, new=user.role)
        if not (before_active == user.is_active and before_role == user.role):
            return
        audit(self.request.user, 'user.updated', user, self.request)


class ClientViewSet(mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """Trainers see only their assigned clients; admins see everyone."""
    permission_classes = [IsTrainerOrAdmin]
    serializer_class = ClientDetailSerializer
    http_method_names = ['get', 'post', 'patch', 'head', 'options']  # POST only reaches the assign-trainer action
    filterset_fields = ['goal', 'experience_level', 'assigned_trainer']
    search_fields = ['user__full_name', 'user__email']

    def get_queryset(self):
        qs = ClientProfile.objects.select_related('user', 'assigned_trainer__user').order_by('user__full_name')
        if self.request.user.role == Role.TRAINER:
            qs = qs.filter(assigned_trainer__user=self.request.user)
        return qs

    def perform_update(self, serializer):
        obj = serializer.save()
        audit(self.request.user, 'client.updated', obj, self.request, fields=list(serializer.validated_data))

    @action(detail=True, methods=['post'], url_path='assign-trainer', permission_classes=[IsAdmin])
    def assign_trainer(self, request, pk=None):
        client = self.get_object()
        tid = request.data.get('trainer')
        trainer = TrainerProfile.objects.select_related('user').filter(pk=tid, user__is_active=True).first() if tid else None
        if tid and trainer is None:
            return Response({'detail': 'Trainer not found.'}, status=status.HTTP_400_BAD_REQUEST)
        client.assigned_trainer = trainer
        client.save(update_fields=['assigned_trainer', 'updated_at'])
        audit(request.user, 'client.trainer_assigned', client, request, trainer=tid)
        if trainer:
            from apps.notifications.services import notify
            notify(trainer.user, 'New client assigned', f'{client.user.full_name} is now one of your clients.', 'workout', '/trainer/clients')
            notify(client.user, 'Trainer assigned', f'{trainer.user.full_name} is now your trainer.', 'workout', '/client/trainer')
        return Response(ClientDetailSerializer(client, context=self.get_serializer_context()).data)


class TrainerViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdmin]
    serializer_class = TrainerListSerializer
    queryset = TrainerProfile.objects.select_related('user').filter(user__is_active=True).order_by('user__full_name')
    search_fields = ['user__full_name', 'specialization']
