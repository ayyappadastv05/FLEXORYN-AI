import json
import secrets
from datetime import timedelta

from django.db.models import Count, Q
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ClientProfile, Role
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.permissions import IsAdmin, IsAnyRole, IsClient
from apps.core.permissions import role_permission
from apps.core.utils import today

from . import services
from .gateways import MockGateway, get_gateway, mock_allowed, verify_webhook
from .models import Membership, MembershipPlan, Offer, Payment
from .serializers import (ActiveOfferSerializer, ExtendSerializer, FailureSerializer, ManualPaymentSerializer, MembershipPlanSerializer,
                          MembershipSerializer, MockCheckoutSerializer, OfferSerializer, PaymentDetailSerializer, PaymentSerializer,
                          QuoteSerializer, ReasonSerializer, VerifySerializer)

IsClientOrAdmin = role_permission(Role.CLIENT, Role.ADMIN)


def _client_profile(user):
    cp = getattr(user, 'client_profile', None)
    if cp is None:
        raise PermissionDenied('Only clients have a membership.')
    return cp


@extend_schema(responses=OpenApiTypes.OBJECT)
class PublicPlansView(APIView):
    """The landing page's pricing section. Only active plans, and only fields that are meant to be public."""
    permission_classes = []
    authentication_classes = []

    def get(self, request):
        rows = MembershipPlan.objects.filter(is_active=True).order_by('duration_days', 'price')
        return Response([{'id': p.id, 'name': p.name, 'description': p.description, 'duration_days': p.duration_days, 'price': str(p.price),
                          'features': p.features, 'is_featured': p.is_featured} for p in rows])


class PlanViewSet(viewsets.ModelViewSet):
    """Everyone signed in can read active plans. Only admins can change them."""
    serializer_class = MembershipPlanSerializer
    pagination_class = None
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_permissions(self):
        return [IsAnyRole()] if self.action in ('list', 'retrieve') else [IsAdmin()]

    def get_queryset(self):
        qs = services.plan_summary() if self.request.user.role == Role.ADMIN else MembershipPlan.objects.filter(is_active=True)
        return qs.order_by('duration_days', 'price')

    def perform_create(self, serializer):
        plan = serializer.save()
        audit(self.request.user, 'plan.created', plan, self.request, name=plan.name, price=str(plan.price))

    def perform_update(self, serializer):
        plan = serializer.save()
        audit(self.request.user, 'plan.updated', plan, self.request, fields=sorted(serializer.validated_data))

    def perform_destroy(self, instance):
        if instance.memberships.exists() or instance.payments.exists():
            instance.is_active = False  # history must stay intact, so a used plan is retired, not deleted
            instance.save()
            audit(self.request.user, 'plan.deactivated', instance, self.request)
        else:
            audit(self.request.user, 'plan.deleted', instance, self.request, name=instance.name)
            instance.delete()


class OfferViewSet(viewsets.ModelViewSet):
    serializer_class = OfferSerializer
    permission_classes = [IsAdmin]
    queryset = Offer.objects.prefetch_related('applicable_plans')
    pagination_class = None
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def perform_create(self, serializer):
        offer = serializer.save()
        audit(self.request.user, 'offer.created', offer, self.request, code=offer.code)

    def perform_update(self, serializer):
        offer = serializer.save()
        audit(self.request.user, 'offer.updated', offer, self.request, code=offer.code)

    def perform_destroy(self, instance):
        if instance.payments.filter(status='paid').exists():
            instance.is_active = False
            instance.save()
        else:
            instance.delete()
        audit(self.request.user, 'offer.removed', instance, self.request, code=instance.code)


class ActiveOffersView(APIView):
    permission_classes = [IsClientOrAdmin]

    def get(self, request):
        from apps.audit.services import get_setting
        if not get_setting('coupons_enabled', True):
            return Response([])
        qs = Offer.objects.filter(is_active=True, valid_from__lte=today(), valid_to__gte=today()).prefetch_related('applicable_plans')
        return Response(ActiveOfferSerializer(qs, many=True).data)


class MyMembershipView(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        cp = _client_profile(request.user)
        st = services.membership_state(cp)
        history = Membership.objects.filter(client=cp).select_related('plan', 'payment')[:20]
        return Response({'state': st['state'], 'days_left': st['days_left'],
                         'current': MembershipSerializer(st['membership']).data if st['membership'] else None,
                         'history': MembershipSerializer(history, many=True).data})


class MembershipViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Admin membership management."""
    permission_classes = [IsAdmin]
    serializer_class = MembershipSerializer
    filterset_fields = ['status', 'plan', 'client']
    search_fields = ['client__user__full_name', 'client__user__email']
    ordering_fields = ['end_date', 'start_date']

    def get_queryset(self):
        qs = Membership.objects.select_related('client__user', 'plan', 'payment')
        flag = self.request.query_params.get('expiring')
        if flag:
            qs = qs.filter(status='active', end_date__gte=today(), end_date__lte=today() + timedelta(days=int(flag)))
        return qs

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        m = services.cancel_membership(request.user, self.get_object(), s.validated_data['reason'], request)
        return Response(MembershipSerializer(m).data)

    @action(detail=True, methods=['post'])
    def extend(self, request, pk=None):
        s = ExtendSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        m = services.extend_membership(request.user, self.get_object(), s.validated_data['days'], request)
        return Response(MembershipSerializer(m).data)


# ---------------------------------------------------------------------------------------------- payments

class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Clients see only their own payments. Admins see all. Trainers and maintenance staff have no access."""
    permission_classes = [IsClientOrAdmin]
    filterset_fields = ['status', 'client', 'plan', 'gateway']
    search_fields = ['receipt_no', 'client__user__full_name', 'gateway_order_id']
    ordering_fields = ['created_at', 'amount', 'paid_at']

    def get_serializer_class(self):
        if getattr(self, 'swagger_fake_view', False):
            return PaymentDetailSerializer if self.action == 'retrieve' else PaymentSerializer
        return PaymentDetailSerializer if self.action == 'retrieve' and self.request.user.role == Role.ADMIN else PaymentSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return Payment.objects.none()
        qs = Payment.objects.select_related('client__user', 'plan', 'offer')
        if self.request.user.role == Role.CLIENT:
            qs = qs.filter(client__user=self.request.user)
        return qs

    @action(detail=True, methods=['post'], permission_classes=[IsAdmin])
    def refund(self, request, pk=None):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        p = services.refund_payment(request.user, self.get_object(), s.validated_data['reason'], request)
        return Response(PaymentDetailSerializer(p).data)

    @action(detail=False, methods=['post'], permission_classes=[IsAdmin])
    def manual(self, request):
        s = ManualPaymentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        client = ClientProfile.objects.filter(pk=s.validated_data['client']).select_related('user').first()
        if client is None:
            raise ServiceError('That client does not exist.')
        p = services.record_manual_payment(request.user, client, s.validated_data['plan'], s.validated_data['method'], request)
        return Response(PaymentDetailSerializer(p).data, status=status.HTTP_201_CREATED)

    def _paid(self):
        p = self.get_object()
        if p.status not in (Payment.Status.PAID, Payment.Status.REFUNDED):
            raise ServiceError('A receipt exists only for paid payments.')
        return p

    @action(detail=True, methods=['get'])
    def receipt(self, request, pk=None):
        from . import receipts
        return Response(receipts.receipt_data(self._paid()))

    @action(detail=True, methods=['get'], url_path='receipt-pdf')
    def receipt_pdf(self, request, pk=None):
        from django.http import HttpResponse
        from . import receipts
        p = self._paid()
        r = HttpResponse(receipts.render_pdf(p), content_type='application/pdf')
        r['Content-Disposition'] = f'attachment; filename="Receipt-{p.receipt_no}.pdf"'
        return r

    @action(detail=True, methods=['post'], url_path='email-receipt')
    def email_receipt(self, request, pk=None):
        """Send the receipt again to the email address on the member's account (a member can only ever send it to themselves)."""
        from . import receipts
        p = self._paid()
        if p.status != Payment.Status.PAID:
            raise ServiceError('A refunded payment has no receipt to email.')
        from django.utils import timezone
        hour_ago = (timezone.now() - timedelta(hours=1)).isoformat(timespec='seconds')
        if sum(1 for e in p.events if e.get('event') == 'receipt_emailed' and e.get('resend') and e.get('at', '') >= hour_ago) >= 5:
            raise ServiceError('You have asked for this receipt several times. Please wait a while and check your spam folder.', 429)
        if not receipts.send_receipt_email(p, resend=True):
            raise ServiceError('The email could not be sent right now. Please try again in a few minutes.', 503)
        return Response({'sent': True, 'email': p.client.user.email})


class QuoteView(APIView):
    permission_classes = [IsClient]
    throttle_scope = 'payments'

    def post(self, request):
        s = QuoteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        q = services.quote(_client_profile(request.user), s.validated_data['plan'], s.validated_data.get('coupon_code'))
        return Response({'plan': q['plan'].pk, 'plan_name': q['plan'].name, 'offer': q['offer'].code if q['offer'] else None,
                         'original_amount': q['original_amount'], 'discount_amount': q['discount_amount'], 'amount': q['amount'], 'currency': 'INR'})


class CreateOrderView(APIView):
    permission_classes = [IsClient]
    throttle_scope = 'payments'

    def post(self, request):
        s = QuoteSerializer(data=request.data)  # the amount is never accepted from the browser, only the plan and code
        s.is_valid(raise_exception=True)
        payment, cfg = services.create_order(_client_profile(request.user), s.validated_data['plan'], s.validated_data.get('coupon_code'))
        audit(request.user, 'payment.order_created', payment, request, amount=str(payment.amount), gateway=payment.gateway)
        return Response({'payment_id': payment.pk, 'order_id': payment.gateway_order_id, 'amount': payment.amount, 'amount_paise': int(payment.amount * 100),
                         'currency': payment.currency, 'plan_name': payment.plan.name, 'gateway': cfg,
                         'prefill': {'name': request.user.full_name, 'email': request.user.email, 'contact': request.user.phone}},
                        status=status.HTTP_201_CREATED)


class MockCheckoutView(APIView):
    """Stands in for the Razorpay checkout window during development. Disabled whenever mock payments are off."""
    permission_classes = [IsClient]
    throttle_scope = 'payments'

    def post(self, request):
        if not mock_allowed():
            raise NotFound()
        s = MockCheckoutSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment = Payment.objects.filter(gateway_order_id=s.validated_data['order_id'], client__user=request.user, gateway='mock').first()
        if payment is None:
            raise NotFound('Order not found.')
        if s.validated_data['outcome'] == 'failure':
            return Response({'outcome': 'failure', 'error': 'Simulated payment failure'})
        pid = f'pay_mock_{secrets.token_hex(8)}'
        return Response({'outcome': 'success', 'order_id': payment.gateway_order_id, 'payment_id': pid,
                         'signature': MockGateway.sign(payment.gateway_order_id, pid), 'mock': True})


class VerifyPaymentView(APIView):
    permission_classes = [IsClient]
    throttle_scope = 'payments'

    def post(self, request):
        s = VerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment = services.verify_payment(request.user, **s.validated_data)
        return Response(PaymentSerializer(payment).data)


class ReportFailureView(APIView):
    permission_classes = [IsClient]
    throttle_scope = 'payments'

    def post(self, request):
        s = FailureSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment = services.report_failure(request.user, **s.validated_data)
        return Response(PaymentSerializer(payment).data)


class PaymentWebhookView(APIView):
    """Gateway to server notification. Trust comes from the HMAC signature over the raw body, not from a login."""
    permission_classes = []
    authentication_classes = []
    throttle_scope = 'webhook'

    def post(self, request):
        raw = request.body
        try:
            valid = verify_webhook(raw, request.headers.get('X-Razorpay-Signature', ''))
        except ServiceError as exc:
            return Response({'detail': exc.message}, status=exc.status_code)
        if not valid:
            audit(None, 'payment.webhook_rejected', request=request, actor_label='webhook')
            return Response({'detail': 'Invalid signature.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            payload = json.loads(raw)
        except ValueError:
            return Response({'detail': 'Invalid JSON.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'result': services.handle_webhook_event(payload)})
