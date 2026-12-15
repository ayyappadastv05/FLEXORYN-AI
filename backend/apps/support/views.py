from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import mixins, viewsets

from apps.accounts.models import Role, User
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.permissions import IsAdmin, role_permission

from . import services
from .models import CATEGORIES, SupportTicket
from .serializers import AssignSerializer, CreateTicketSerializer, TicketFeedbackSerializer, ReplySerializer, StatusSerializer, TicketDetailSerializer, TicketSerializer

IsTicketUser = role_permission(Role.CLIENT, Role.TRAINER, Role.ADMIN)


class TicketViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """Members raise and follow tickets. An administrator sees all of them; a trainer sees only those routed to them."""
    permission_classes = [IsTicketUser]
    serializer_class = TicketSerializer
    filterset_fields = ['status', 'category', 'priority']
    search_fields = ['ticket_number', 'subject', 'requester__full_name']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return SupportTicket.objects.none()
        u = self.request.user
        qs = SupportTicket.objects.select_related('requester', 'owner').prefetch_related('events')
        if u.role == Role.CLIENT:
            qs = qs.filter(requester=u)
        elif u.role == Role.TRAINER:
            qs = qs.filter(owner=u)
        p = self.request.query_params
        if p.get('mine') == '1':
            qs = qs.filter(owner=u)
        if p.get('overdue') == '1':
            from django.utils import timezone
            qs = qs.filter(status__in=services.OPEN_STATES, due_at__lt=timezone.now())
        return qs

    def get_serializer_class(self):
        return TicketDetailSerializer if self.action == 'retrieve' else TicketSerializer

    @extend_schema(request=CreateTicketSerializer, responses=TicketDetailSerializer)
    def create(self, request, *args, **kwargs):
        s = CreateTicketSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        t = services.create_ticket(request.user, **s.validated_data)
        audit(request.user, 'support.create', t, request, category=t.category)
        return Response(TicketDetailSerializer(t, context={'request': request}).data, status=status.HTTP_201_CREATED)

    def _detail(self, t, request):
        t.refresh_from_db()
        return Response(TicketDetailSerializer(self.get_queryset().get(pk=t.pk), context={'request': request}).data)

    @extend_schema(request=ReplySerializer, responses=TicketDetailSerializer)
    @action(detail=True, methods=['post'])
    def reply(self, request, pk=None):
        t = self.get_object()
        s = ReplySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.add_message(request.user, t, s.validated_data['body'], s.validated_data['is_internal'])
        return self._detail(t, request)

    @extend_schema(request=StatusSerializer, responses=TicketDetailSerializer)
    @action(detail=True, methods=['post'])
    def status(self, request, pk=None):
        t = self.get_object()
        s = StatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.change_status(request.user, t, s.validated_data['to'], s.validated_data['note'])
        audit(request.user, 'support.status', t, request, to=t.status)
        return self._detail(t, request)

    @extend_schema(request=AssignSerializer, responses=TicketDetailSerializer)
    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        t = self.get_object()
        s = AssignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        owner = None
        if d.get('owner'):
            owner = User.objects.filter(pk=d['owner'], is_active=True).first()
            if owner is None:
                raise NotFound('That user does not exist.')
        services.assign(request.user, t, owner, d.get('priority'), d.get('due_at'))
        audit(request.user, 'support.assign', t, request, owner=owner.email if owner else None)
        return self._detail(t, request)

    @extend_schema(request=None, responses=TicketDetailSerializer)
    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        t = self.get_object()
        services.close(request.user, t)
        return self._detail(t, request)

    @extend_schema(request=TicketFeedbackSerializer, responses=TicketDetailSerializer)
    @action(detail=True, methods=['post'])
    def feedback(self, request, pk=None):
        t = self.get_object()
        s = TicketFeedbackSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.give_feedback(request.user, t, s.validated_data['rating'], s.validated_data['comment'])
        return self._detail(t, request)


@extend_schema(responses=OpenApiTypes.OBJECT)
class SupportStatsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({**services.stats(), 'categories': [{'value': v, 'label': l} for v, l in CATEGORIES]})


@extend_schema(responses=OpenApiTypes.OBJECT)
class SupportMetaView(APIView):
    """Categories and who can own a ticket, for the forms."""
    permission_classes = [IsTicketUser]

    def get(self, request):
        owners = []
        if request.user.role == Role.ADMIN:
            owners = [{'id': u.pk, 'name': u.full_name, 'role': u.role} for u in User.objects.filter(role__in=[Role.ADMIN, Role.TRAINER], is_active=True).order_by('full_name')]
        return Response({'categories': [{'value': v, 'label': l} for v, l in CATEGORIES], 'owners': owners,
                         'note': 'Machine faults are reported by scanning the QR code on the machine, not here.'})
