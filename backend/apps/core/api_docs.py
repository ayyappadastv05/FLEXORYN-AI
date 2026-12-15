"""OpenAPI documentation for the hand-written APIViews.

ModelViewSets document themselves from their serializers. The plain APIViews (login, payments, scan, chat, analytics...)
build their request and response by hand, so their shapes are declared here, in one place, and attached to the views
when the app starts. Nothing in this module changes how an endpoint behaves; it only feeds the generated /api/schema/
and /api/docs/ pages that the frontend and the README refer to.
"""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers as s

DETAIL = inline_serializer('Detail', {'detail': s.CharField()})
OBJECT = OpenApiTypes.OBJECT


def _obj(_name, _many=False, **fields):
    return inline_serializer(_name, fields, many=_many)


def _apply(view, **kw):
    extend_schema(**kw)(view)


def _guard_querysets():
    """During schema generation there is no signed-in user, so a get_queryset() that reads request.user would crash.
    Wrap each one so that, only while the schema is being built, it returns an empty queryset of the right model."""
    import importlib
    import inspect
    from rest_framework.generics import GenericAPIView
    for app in ('accounts', 'ai', 'analytics', 'audit', 'equipment', 'maintenance', 'memberships', 'notifications', 'workouts'):
        module = importlib.import_module(f'apps.{app}.views')
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if not issubclass(cls, GenericAPIView) or 'get_queryset' not in cls.__dict__ or getattr(cls.get_queryset, '_schema_guarded', False):
                continue
            original = cls.get_queryset

            def get_queryset(self, _original=original, _cls=cls):
                if getattr(self, 'swagger_fake_view', False):
                    qs = getattr(_cls, 'queryset', None)
                    if qs is not None:
                        return qs.none()
                    try:
                        return self.get_serializer_class().Meta.model._default_manager.none()
                    except Exception:   # noqa: BLE001 - fall through to the real implementation
                        pass
                return _original(self)

            get_queryset._schema_guarded = True
            cls.get_queryset = get_queryset


def document():
    _guard_querysets()
    from apps.accounts import views as acc
    from apps.accounts.models import OneTimeCode
    from apps.accounts.serializers import (ChangePasswordSerializer, DemoLoginSerializer, LoginSerializer, MeUpdateSerializer, OtpRegisterDetailsSerializer,
                                           OtpRegisterVerifySerializer, OtpRequestSerializer, OtpVerifySerializer, RegisterSerializer, UserSerializer)
    from apps.ai import views as ai
    from apps.ai.serializers import ChatHistorySerializer, ChatInSerializer
    from apps.analytics import views as an
    from apps.audit import views as audit
    from apps.audit.serializers import SettingUpdateSerializer
    from apps.core import views as core
    from apps.equipment import views as eq
    from apps.equipment.serializers import ScanUsageSerializer, UsageSerializer
    from apps.memberships import views as ms
    from apps.memberships.serializers import (ActiveOfferSerializer, FailureSerializer, MembershipSerializer, MockCheckoutSerializer, PaymentSerializer,
                                              QuoteSerializer, VerifySerializer)
    from apps.notifications import views as nt
    from apps.notifications.serializers import BroadcastSerializer

    tokens = {'user': UserSerializer(), 'access': s.CharField(), 'refresh': s.CharField()}
    session = _obj('AuthSession', **tokens)

    # ------------------------------------------------------------------------------------------- auth
    _apply(acc.RegisterView, request=RegisterSerializer, responses={201: session}, auth=[], tags=['Auth'], summary='Create a client account',
           description='Self-registration always creates a Client. Trainer, maintenance and admin accounts are created by an administrator.')
    _apply(acc.LoginView, request=LoginSerializer, responses={200: session, 400: DETAIL, 401: DETAIL}, auth=[], tags=['Auth'], summary='Sign in',
           description='Returns a short-lived access token and a rotating refresh token. `portal` may name the portal the user is signing in to; a role that does not belong there is refused.')
    sent = _obj('OtpSent', sent=s.BooleanField(), channel=s.ChoiceField(choices=OneTimeCode.Channel.choices), live=s.BooleanField(help_text='False in development: no real email leaves the server.'), destination=s.CharField(help_text='Masked, for example a***@example.com'),
                expires_in=s.IntegerField(), resend_in=s.IntegerField(), demo_code=s.CharField(required=False, help_text='Only present while the server runs in demo mode.'))
    _apply(acc.AuthConfigView, responses={200: _obj('AuthConfig', demo_mode=s.BooleanField(), email_live=s.BooleanField(), password_login=s.BooleanField(),
                                                   otp=s.DictField(child=s.IntegerField()), demo_accounts=s.ListField(child=s.DictField(), required=False))},
           auth=[], tags=['Auth'], summary='What the sign-in screens may offer', description='Public. Says whether demo mode is on and whether email codes are really delivered on this server.')
    _apply(acc.OtpRequestView, request=OtpRequestSerializer, responses={200: sent, 400: DETAIL, 429: DETAIL, 503: DETAIL}, auth=[], tags=['Auth'], summary='Send a sign-in code',
           description='Send a one-time code to an email address. The reply is the same whether or not the account exists. Codes are 6 digits, work once and expire in 5 minutes.')
    _apply(acc.OtpVerifyView, request=OtpVerifySerializer, responses={200: session, 401: DETAIL, 403: DETAIL}, auth=[], tags=['Auth'], summary='Sign in with a code')
    _apply(acc.OtpRegisterRequestView, request=OtpRegisterDetailsSerializer, responses={200: sent, 400: DETAIL, 429: DETAIL, 503: DETAIL}, auth=[], tags=['Auth'],
           summary='Start registration: check the details and send a code', description='Nothing is created yet. The code goes to the email address. The mobile number is optional and is only stored as a contact detail.')
    _apply(acc.OtpRegisterView, request=OtpRegisterVerifySerializer, responses={201: session, 400: DETAIL, 401: DETAIL}, auth=[], tags=['Auth'], summary='Finish registration with the code',
           description='Creates a Client account and signs it in. The account has no password until the member sets one.')
    _apply(acc.DemoLoginView, request=DemoLoginSerializer, responses={200: session, 400: DETAIL, 404: DETAIL}, auth=[], tags=['Auth'], summary='Demo sign-in (demo mode only)',
           description='Signs in as the demo account for a role. Answers 404 unless the server runs with DEMO_MODE on.')
    _apply(acc.LogoutView, request=_obj('LogoutRequest', refresh=s.CharField()), responses={204: None}, tags=['Auth'], summary='Sign out (blacklists the refresh token)')
    _apply(acc.ChangePasswordView, request=ChangePasswordSerializer, responses={200: DETAIL}, tags=['Auth'], summary='Change password')
    _apply(acc.MeView, request=MeUpdateSerializer, responses={200: UserSerializer}, tags=['Auth'], summary='My profile', description='GET returns the signed-in user. PATCH updates the editable profile fields.')

    # ------------------------------------------------------------------------------------------- memberships and payments
    _apply(ms.MyMembershipView, responses={200: _obj('MyMembership', state=s.ChoiceField(['none', 'active', 'expiring', 'expired', 'cancelled']), days_left=s.IntegerField(),
                                                 current=MembershipSerializer(allow_null=True), history=MembershipSerializer(many=True))},
           tags=['Memberships'], summary='My membership state and history')
    _apply(ms.ActiveOffersView, responses={200: ActiveOfferSerializer(many=True)}, tags=['Memberships'], summary='Offers a client can use today')
    quote = _obj('Quote', plan=s.IntegerField(), plan_name=s.CharField(), offer=s.CharField(allow_null=True), original_amount=s.DecimalField(10, 2),
                 discount_amount=s.DecimalField(10, 2), amount=s.DecimalField(10, 2), currency=s.CharField())
    _apply(ms.QuoteView, request=QuoteSerializer, responses={200: quote}, tags=['Payments'], summary='Price a plan with an optional offer code',
           description='The server computes every amount. The browser never sends a price.')
    order = _obj('PaymentOrder', payment_id=s.IntegerField(), order_id=s.CharField(), amount=s.DecimalField(10, 2), amount_paise=s.IntegerField(), currency=s.CharField(),
                 plan_name=s.CharField(), gateway=s.JSONField(), prefill=_obj('Prefill', name=s.CharField(), email=s.CharField(), contact=s.CharField()))
    _apply(ms.CreateOrderView, request=QuoteSerializer, responses={201: order}, tags=['Payments'], summary='Create a payment order',
           description='Creates a Razorpay order (or, in development only, a clearly labelled mock order). Nothing is activated yet.')
    _apply(ms.MockCheckoutView, request=MockCheckoutSerializer, responses={200: OBJECT}, tags=['Payments'], summary='Development-only mock checkout',
           description='Only available when PAYMENT_ALLOW_MOCK is on and no Razorpay keys are configured. Returns a server-signed result the verify endpoint will accept.')
    _apply(ms.VerifyPaymentView, request=VerifySerializer, responses={200: PaymentSerializer}, tags=['Payments'], summary='Verify a payment signature',
           description='The server checks the HMAC signature. The membership is activated only here (or by the signed webhook), never because the browser says it succeeded.')
    _apply(ms.ReportFailureView, request=FailureSerializer, responses={200: PaymentSerializer}, tags=['Payments'], summary='Report that checkout failed or was cancelled')
    _apply(ms.PaymentWebhookView, request=OBJECT, responses={200: _obj('WebhookResult', result=s.CharField()), 400: DETAIL}, auth=[], tags=['Payments'],
           parameters=[OpenApiParameter('X-Razorpay-Signature', str, OpenApiParameter.HEADER, required=True, description='HMAC-SHA256 of the raw body')],
           summary='Razorpay webhook', description='Verified against the raw request body. Duplicate deliveries are harmless (idempotent).')

    # ------------------------------------------------------------------------------------------- notifications
    _apply(nt.UnreadCountView, responses={200: _obj('UnreadCount', unread=s.IntegerField())}, tags=['Notifications'], summary='Unread notification count')
    _apply(nt.MarkReadView, request=None, responses={200: _obj('Updated', updated=s.IntegerField()), 404: _obj('NotUpdated', updated=s.IntegerField())}, tags=['Notifications'], summary='Mark one notification read')
    _apply(nt.MarkAllReadView, request=None, responses={200: _obj('UpdatedAll', updated=s.IntegerField())}, tags=['Notifications'], summary='Mark all my notifications read')
    _apply(nt.BroadcastView, request=BroadcastSerializer, responses={201: _obj('BroadcastSent', sent=s.IntegerField())}, tags=['Notifications'], summary='Send an announcement to a role (admin)')
    _apply(nt.SentBroadcastsView, responses={200: _obj('SentBroadcast', _many=True, at=s.DateTimeField(), by=s.CharField(), audience=s.CharField(required=False), title=s.CharField(required=False), recipients=s.IntegerField(required=False))},
           tags=['Notifications'], summary='Announcements already sent (from the audit log)')

    # ------------------------------------------------------------------------------------------- admin and core
    setting = _obj('SystemSettingRow', _many=True, key=s.CharField(), value=s.JSONField(), description=s.CharField(), is_default=s.BooleanField())
    _apply(audit.SettingsView, responses={200: setting}, tags=['Admin'], summary='List system settings', description='Every setting with its description and whether it is still at the default.')
    _apply(audit.SettingDetailView, request=SettingUpdateSerializer, responses={200: OBJECT, 404: DETAIL}, tags=['Admin'], summary='Read or change one setting',
           description='GET returns the setting. PATCH changes its value; the new value is validated for that key and the change is audited.')
    _apply(core.PermissionMatrixView, responses={200: _obj('PermissionMatrix', roles=s.ListField(child=s.CharField()),
                                                         rows=_obj('PermissionRow', _many=True, capability=s.CharField(), access=s.JSONField()))}, tags=['Admin'], summary='Role permission matrix')
    _apply(core.HealthView, responses={200: _obj('Health', status=s.CharField())}, auth=[], tags=['Core'], summary='Health check')

    # ------------------------------------------------------------------------------------------- equipment QR
    _apply(eq.ScanView, responses={200: OBJECT}, auth=[], tags=['Equipment'], summary='What a QR scan shows',
           description='Public. Returns only non-sensitive facts (name, location, status, availability). A signed-in client or trainer also gets report/usage actions; staff get internal details and open tasks.')
    _apply(eq.ScanUsageView, request=ScanUsageSerializer, responses={201: UsageSerializer, 400: DETAIL}, tags=['Equipment'], summary='Log minutes used on a scanned machine')

    # ------------------------------------------------------------------------------------------- AI
    _apply(ai.ChatView, request=ChatInSerializer, responses={200: _obj('ChatAnswer', reply=s.CharField(), source=s.ChoiceField(['gemini', 'rules', 'safety']), citations=s.JSONField(),
                                                                       remaining_today=s.IntegerField(), limit=s.IntegerField())}, tags=['AI'], summary='Ask the assistant',
           description='Answers use only data the caller may see. Medical, self-harm and supplement-dose questions get a fixed safety reply and are never sent to the model.')
    _apply(ai.ChatHistoryView, responses={200: ChatHistorySerializer(many=True), 204: None}, tags=['AI'], summary='My chat history (GET) / clear it (DELETE)')
    _apply(ai.AIStatusView, responses={200: _obj('AIStatus', gemini_available=s.BooleanField(), engine=s.ChoiceField(['gemini', 'rules']), remaining_today=s.IntegerField(),
                                                daily_limit=s.IntegerField(), notice=s.CharField())}, tags=['AI'], summary='Which engine is answering, and how many questions remain today')

    # ------------------------------------------------------------------------------------------- analytics and reports
    dash = lambda who: dict(responses={200: OBJECT}, tags=['Analytics'], description=f'Every figure is computed from stored records at request time. {who}')
    _apply(an.ClientAnalyticsView, summary='Client dashboard data', **dash('Weekly sessions, streak, adherence, muscle balance, weight trend, recovery, membership.'))
    _apply(an.TrainerAnalyticsView, summary='Trainer dashboard data', **dash('Assigned clients only; body measurements appear only for clients who opted in.'))
    _apply(an.MaintenanceAnalyticsView, summary='Maintenance dashboard data', **dash('Tasks by status and priority, overdue, repair time, complaints per week, fault categories, risk, downtime, stock.'))
    _apply(an.AdminAnalyticsView, summary='Admin dashboard data', **dash('Members, revenue by month, plan mix, equipment availability, usage, trainer ratings, approvals.'))
    _apply(an.InsightsView, summary='Plain-language findings', **dash('Observations from fixed rules, scoped to the caller\'s role. Not AI predictions.'))
    _apply(an.WorkflowView, summary='Workflow monitor', **dash('Counts at each stage of complaint, repair and adaptation, plus items stuck for over 48 hours.'))
    _apply(an.ReportListView, responses={200: _obj('ReportLink', _many=True, name=s.CharField(), url=s.CharField())}, tags=['Reports'], summary='CSV reports my role may export')
    _apply(an.ReportView, responses={(200, 'text/csv'): OpenApiTypes.STR}, tags=['Reports'], summary='Download a CSV report',
           parameters=[OpenApiParameter('from', OpenApiTypes.DATE, description='Include rows on or after this date'), OpenApiParameter('to', OpenApiTypes.DATE, description='Include rows on or before this date')],
           description='Cells that begin with = + - @ are prefixed with an apostrophe so a spreadsheet cannot run them as formulas. Every export is audited.')
