from django.db.models import OuterRef, Q, Subquery
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.http import FileResponse, Http404

from apps.accounts.models import Role
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.permissions import IsAdmin, IsAnyRole, IsClientOrTrainer, IsMaintenanceOrAdmin
from apps.equipment.models import Equipment

from . import risk as risk_service
from . import services
from .models import Complaint, FaultReport, MaintenanceHistory, MaintenanceRiskAssessment, MaintenanceTask, PreventiveSchedule, SparePart
from .serializers import (AssignSerializer, CompleteSerializer, ComplaintCreateSerializer, ComplaintSerializer, DecisionSerializer, EtaSerializer, FaultReportSerializer,
                          InspectFaultSerializer, VerifySerializer,
                          HistorySerializer, MaintenanceTaskSerializer, NoteSerializer, PreventiveScheduleSerializer, ReasonSerializer, ReviewSerializer,
                          RiskSerializer, SparePartSerializer, TaskCreateSerializer, UsePartSerializer)

STAFF = (Role.MAINTENANCE, Role.ADMIN)


class ComplaintViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Clients and trainers report and follow their own complaints. Staff see the whole queue."""
    serializer_class = ComplaintSerializer
    filterset_fields = ['status', 'equipment']
    search_fields = ['description', 'equipment__name', 'equipment__code']
    throttle_scope = None

    def get_permissions(self):
        return [IsClientOrTrainer()] if self.action == 'create' else [IsAnyRole()]

    def get_throttles(self):
        from rest_framework.throttling import ScopedRateThrottle
        if self.action == 'create':
            t = ScopedRateThrottle()
            t.scope = 'upload'
            return [t]
        return super().get_throttles()

    def get_queryset(self):
        qs = Complaint.objects.select_related('equipment', 'reporter', 'fault_report')
        u = self.request.user
        if u.role in STAFF:
            return qs
        return qs.filter(reporter=u)  # a reporter can only ever see their own

    def create(self, request, *args, **kwargs):
        s = ComplaintCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        complaint, fault = services.submit_complaint(request.user, d['equipment'], d['description'], d.get('safety_concern', False), d.get('photo'), request,
                                                     category=d.get('category', 'other'), urgency_note=d.get('urgency_note', ''), video=d.get('video'))
        complaint = self.get_queryset().get(pk=complaint.pk)   # reload so the status shown is the one after the workflow moved the machine
        return Response(ComplaintSerializer(complaint, context={'request': request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], url_path=r'evidence/(?P<kind>photo|video)')
    def evidence(self, request, pk=None, kind=None):
        """Photos and videos are served only to the reporter and staff, never from a public URL."""
        f = getattr(self.get_object(), kind)
        if not f:
            raise Http404
        return FileResponse(f.open('rb'), as_attachment=False)


class FaultReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = FaultReportSerializer
    filterset_fields = ['confirmation_status', 'ai_priority', 'equipment', 'source', 'ai_source']
    search_fields = ['description', 'equipment__name', 'equipment__code']
    queryset = FaultReport.objects.select_related('equipment', 'complaint__reporter', 'confirmed_by')

    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        fault = services.accept_complaint(request.user, self.get_object(), request)
        return Response(FaultReportSerializer(FaultReport.objects.get(pk=fault.pk), context={'request': request}).data)

    @action(detail=True, methods=['post'])
    def inspect(self, request, pk=None):
        s = InspectFaultSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        fault = self.get_object()
        services.inspect_fault(request.user, fault, request=request, **s.validated_data)
        return Response(FaultReportSerializer(FaultReport.objects.get(pk=fault.pk), context={'request': request}).data)

    @action(detail=True, methods=['get'], url_path=r'evidence/(?P<kind>photo|video)')
    def evidence(self, request, pk=None, kind=None):
        c = self.get_object().complaint
        f = getattr(c, kind) if c else None
        if not f:
            raise Http404
        return FileResponse(f.open('rb'), as_attachment=False)

    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        s = ReviewSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        fault = services.review_fault(request.user, self.get_object(), d['decision'], d.get('category'), d.get('priority'), d.get('notes', ''), request)
        return Response(FaultReportSerializer(fault, context={'request': request}).data)


class TaskViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Technicians see tasks assigned to them plus unassigned ones. Admins see everything."""
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = MaintenanceTaskSerializer
    filterset_fields = ['status', 'priority', 'task_type', 'equipment', 'assigned_to', 'approval_status']
    search_fields = ['title', 'equipment__name', 'equipment__code']
    ordering_fields = ['created_at', 'due_date', 'priority']
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return MaintenanceTask.objects.none()
        qs = MaintenanceTask.objects.select_related('equipment', 'assigned_to__user', 'fault_report')
        u = self.request.user
        if u.role == Role.MAINTENANCE:
            qs = qs.filter(Q(assigned_to__user=u) | Q(assigned_to__isnull=True))
        if self.request.query_params.get('mine') and u.role == Role.MAINTENANCE:
            qs = qs.filter(assigned_to__user=u)
        return qs

    def create(self, request, *args, **kwargs):
        s = TaskCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = dict(s.validated_data)
        assigned = d.pop('assigned_to', None)
        if request.user.role == Role.MAINTENANCE and assigned and assigned.user_id != request.user.pk:
            raise ServiceError('Technicians can only assign tasks to themselves.', 403)
        task = services.create_task(request.user, d.pop('equipment'), d.pop('title'), fault=d.pop('fault_report', None), assigned_to=assigned, request=request, **d)
        return Response(MaintenanceTaskSerializer(task).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        task = self.get_object()
        if task.status in ('completed', 'cancelled'):
            raise ServiceError('Closed tasks cannot be edited.')
        if 'assigned_to' in request.data:
            raise ServiceError('Use the assign action to change the technician.')
        return super().partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        task = serializer.save()
        audit(self.request.user, 'task.updated', task, self.request, fields=sorted(serializer.validated_data))

    def _out(self, task):
        return Response(MaintenanceTaskSerializer(MaintenanceTask.objects.select_related('equipment', 'assigned_to__user').get(pk=task.pk), context={'request': self.request}).data)

    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        s = AssignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._out(services.assign_task(request.user, self.get_object(), s.validated_data['staff'], request))

    @action(detail=True, methods=['post'])
    def claim(self, request, pk=None):
        staff = getattr(request.user, 'maintenance_profile', None)
        if staff is None:
            raise ServiceError('Only maintenance technicians can claim tasks.')
        return self._out(services.assign_task(request.user, self.get_object(), staff, request))

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        return self._out(services.start_task(request.user, self.get_object(), request))

    @action(detail=True, methods=['post'])
    def hold(self, request, pk=None):
        s = NoteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._out(services.set_awaiting_parts(request.user, self.get_object(), s.validated_data.get('note', ''), request))

    @action(detail=True, methods=['post'], url_path='use-part')
    def use_part(self, request, pk=None):
        s = UsePartSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.use_part(request.user, self.get_object(), s.validated_data['part'], s.validated_data['quantity'], request)
        return self._out(self.get_object())

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        s = CompleteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._out(services.complete_task(request.user, self.get_object(), s.validated_data['resolution_notes'], s.validated_data.get('actual_cost'), request, s.validated_data.get('evidence')))

    @action(detail=True, methods=['post'])
    def eta(self, request, pk=None):
        s = EtaSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._out(services.set_eta(request.user, self.get_object(), s.validated_data['eta_at'], request))

    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        s = VerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        return self._out(services.verify_repair(request.user, self.get_object(), d['outcome'], d.get('notes', ''), d.get('safety_confirmed', False), request))

    @action(detail=True, methods=['get'], url_path='evidence')
    def evidence(self, request, pk=None):
        f = self.get_object().completion_evidence
        if not f:
            raise Http404
        return FileResponse(f.open('rb'))

    @action(detail=True, methods=['post'], permission_classes=[IsAdmin])
    def decide(self, request, pk=None):
        s = DecisionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._out(services.decide_approval(request.user, self.get_object(), s.validated_data['approve'], s.validated_data.get('note', ''), request))

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._out(services.cancel_task(request.user, self.get_object(), s.validated_data['reason'], request))

    @action(detail=True, methods=['get'])
    def history(self, request, pk=None):
        return Response(HistorySerializer(self.get_object().history.select_related('equipment', 'performed_by'), many=True).data)


class SparePartViewSet(viewsets.ModelViewSet):
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = SparePartSerializer
    queryset = SparePart.objects.all()
    search_fields = ['name', 'sku', 'supplier']
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_permissions(self):
        return [IsAdmin()] if self.action == 'destroy' else super().get_permissions()

    def get_queryset(self):
        qs = SparePart.objects.all()
        if self.request.query_params.get('low'):
            from django.db.models import F
            qs = qs.filter(quantity__lte=F('reorder_level'))
        return qs

    def perform_create(self, serializer):
        audit(self.request.user, 'part.created', serializer.save(), self.request)

    def perform_update(self, serializer):
        audit(self.request.user, 'part.updated', serializer.save(), self.request, fields=sorted(serializer.validated_data))

    def perform_destroy(self, instance):
        if instance.usage.exists():
            raise ServiceError('This part has been used on tasks, so it is kept for the record. Set its stock to 0 instead.')
        instance.delete()


class ScheduleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = PreventiveScheduleSerializer
    queryset = PreventiveSchedule.objects.select_related('equipment')
    filterset_fields = ['equipment', 'is_active']
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def perform_create(self, serializer):
        audit(self.request.user, 'schedule.created', serializer.save(), self.request)

    def perform_update(self, serializer):
        audit(self.request.user, 'schedule.updated', serializer.save(), self.request, fields=sorted(serializer.validated_data))

    def perform_destroy(self, instance):
        pk = instance.pk
        instance.delete()
        audit(self.request.user, 'schedule.deleted', ('PreventiveSchedule', pk), self.request)

    @action(detail=False, methods=['post'], url_path='generate-due')
    def generate_due(self, request):
        made = services.generate_due_tasks()
        audit(request.user, 'schedule.generate_due', request=request, created=len(made))
        return Response({'created': len(made), 'tasks': [t.pk for t in made]})


class HistoryListView(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = HistorySerializer
    filterset_fields = ['equipment', 'kind', 'task']
    search_fields = ['summary', 'equipment__name', 'equipment__code']
    queryset = MaintenanceHistory.objects.select_related('equipment', 'performed_by')


class RiskViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Latest explainable risk score for each machine."""
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = RiskSerializer
    filterset_fields = ['level']
    pagination_class = None

    def get_queryset(self):
        latest = MaintenanceRiskAssessment.objects.filter(equipment=OuterRef('equipment')).order_by('-created_at', '-id').values('pk')[:1]
        return (MaintenanceRiskAssessment.objects.filter(pk=Subquery(latest)).exclude(equipment__status='retired')
                .select_related('equipment').order_by('-score'))

    @action(detail=False, methods=['post'])
    def refresh(self, request):
        results = risk_service.assess_all(create_alerts=True)
        audit(request.user, 'risk.refreshed', request=request, machines=len(results))
        return Response({'scored': len(results), 'high': sum(1 for r in results if r.level == 'high'), 'model_version': risk_service.MODEL_VERSION,
                         'note': 'Weighted rules, not machine learning. Each score lists the factors behind it.'})
