from django.db.models import Count, Max, OuterRef, Q, Subquery
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.audit.services import log as audit
from apps.core.permissions import IsAnyRole, IsClientOrTrainer, IsMaintenanceOrAdmin

from . import services
from .constants import EQUIPMENT_TYPES, STATUS_CHOICES, STATUS_LABELS, availability
from .models import Equipment, EquipmentStatusHistory
from .serializers import (EquipmentPublicSerializer, EquipmentSerializer, InspectionSerializer, ScanUsageSerializer, StatusChangeSerializer,
                          StatusHistorySerializer, UsageSerializer)

STAFF = (Role.MAINTENANCE, Role.ADMIN)


def _annotated(qs):
    from apps.maintenance.models import MaintenanceRiskAssessment
    latest = MaintenanceRiskAssessment.objects.filter(equipment=OuterRef('pk')).order_by('-created_at', '-id')
    return qs.annotate(
        open_tasks=Count('tasks', filter=Q(tasks__status__in=['open', 'assigned', 'in_progress', 'awaiting_parts', 'awaiting_approval']), distinct=True),
        last_inspection_at=Max('inspections__inspected_at'),
        risk_score=Subquery(latest.values('score')[:1]), risk_level=Subquery(latest.values('level')[:1])).order_by('equipment_type', 'code')   # aggregates drop Meta.ordering; without this pages of the list can repeat or skip machines


class EquipmentViewSet(viewsets.ModelViewSet):
    """Everyone signed in can see what is available. Only maintenance staff and admins can manage machines."""
    filterset_fields = ['status', 'equipment_type', 'location']
    search_fields = ['name', 'code', 'brand', 'location', 'backup_code']
    ordering_fields = ['code', 'name', 'status', 'installed_on', 'status_changed_at']
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'summary', 'types'):
            return [IsAnyRole()]
        return [IsMaintenanceOrAdmin()]

    def _staff(self):
        return self.request.user.role in STAFF

    def get_serializer_class(self):
        if getattr(self, 'swagger_fake_view', False):   # document the full (staff) shape
            return EquipmentSerializer
        return EquipmentSerializer if self._staff() else EquipmentPublicSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return Equipment.objects.none()
        qs = Equipment.objects.all()
        if not self._staff():
            return qs.exclude(status='retired')
        return _annotated(qs)

    def perform_create(self, serializer):
        eq = serializer.save()
        audit(self.request.user, 'equipment.created', eq, self.request, code=eq.code)
        from apps.maintenance.services import add_history
        add_history(eq, 'task', f'Equipment added to inventory ({eq.code})', performed_by=self.request.user)

    def perform_update(self, serializer):
        eq = serializer.save()
        audit(self.request.user, 'equipment.updated', eq, self.request, fields=sorted(serializer.validated_data))

    @action(detail=False, methods=['get'])
    def types(self, request):
        return Response([{'value': v, 'label': l} for v, l in EQUIPMENT_TYPES])

    @action(detail=False, methods=['get'])
    def summary(self, request):
        qs = Equipment.objects.exclude(status='retired')
        by_status = {s: 0 for s, _ in STATUS_CHOICES}
        for row in Equipment.objects.values('status').annotate(n=Count('id')):
            by_status[row['status']] = row['n']
        grouped = {'available': 0, 'limited': 0, 'unavailable': 0}
        for s, n in by_status.items():
            if s != 'retired':
                grouped[availability(s)] += n
        return Response({'total': qs.count(), 'by_status': [{'status': s, 'label': STATUS_LABELS[s], 'count': n} for s, n in by_status.items()], 'availability': grouped})

    @action(detail=True, methods=['get'])
    def qr(self, request, pk=None):
        eq = self.get_object()
        # ?label=1 adds the machine name and the 5-digit backup number under the QR (the picture to print).
        resp = HttpResponse(services.qr_label_png(eq) if request.query_params.get('label') else services.qr_png(eq), content_type='image/png')
        if request.query_params.get('download'):
            resp['Content-Disposition'] = f'attachment; filename="qr-{eq.code}.png"'
        resp['Cache-Control'] = 'no-store'
        return resp

    @action(detail=True, methods=['post'], url_path='regenerate-qr')
    def regenerate_qr(self, request, pk=None):
        eq = services.regenerate_qr(self.get_object(), request.user, request)
        return Response({'qr_url': services.scan_url(eq), 'detail': 'A new QR code was issued. Reprint the label: the old one no longer works.'})

    @action(detail=True, methods=['post'], url_path='set-status')
    def set_status(self, request, pk=None):
        s = StatusChangeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        eq = services.change_status(self.get_object(), s.validated_data['status'], request.user, s.validated_data.get('reason', ''), request=request)
        return Response(EquipmentSerializer(_annotated(Equipment.objects.filter(pk=eq.pk)).get()).data)

    @action(detail=True, methods=['get'], url_path='status-history')
    def status_history(self, request, pk=None):
        return Response(StatusHistorySerializer(self.get_object().status_history.select_related('changed_by')[:100], many=True).data)

    @action(detail=True, methods=['get', 'post'])
    def usage(self, request, pk=None):
        eq = self.get_object()
        if request.method == 'POST':
            s = UsageSerializer(data=request.data)
            s.is_valid(raise_exception=True)
            row = services.log_usage(eq, request.user, s.validated_data['minutes'], s.validated_data.get('used_on'), 'manual', s.validated_data.get('sessions', 1))
            return Response(UsageSerializer(row).data, status=status.HTTP_201_CREATED)
        return Response(UsageSerializer(eq.usage.select_related('user')[:100], many=True).data)

    @action(detail=True, methods=['get', 'post'])
    def inspections(self, request, pk=None):
        eq = self.get_object()
        if request.method == 'POST':
            s = InspectionSerializer(data=request.data)
            s.is_valid(raise_exception=True)
            d = s.validated_data
            insp = services.record_inspection(eq, request.user, d['result'], d.get('checklist'), d.get('notes', ''), new_status=d.get('set_status'), request=request)
            return Response(InspectionSerializer(insp).data, status=status.HTTP_201_CREATED)
        return Response(InspectionSerializer(eq.inspections.select_related('inspector')[:50], many=True).data)

    @action(detail=True, methods=['get'])
    def timeline(self, request, pk=None):
        """One chronological story of the machine: status changes, complaints, inspections, repairs, parts and approvals."""
        eq = self.get_object()
        rows = [{'at': h.occurred_at, 'type': h.kind, 'summary': h.summary, 'by': h.performed_by.full_name if h.performed_by else 'System', 'cost': h.cost}
                for h in eq.maintenance_history.select_related('performed_by')[:200]]
        rows += [{'at': h.changed_at, 'type': 'status', 'summary': f'Status: {STATUS_LABELS[h.old_status]} to {STATUS_LABELS[h.new_status]}. {h.reason}'.strip(),
                  'by': h.changed_by.full_name if h.changed_by else 'System', 'cost': 0}
                 for h in eq.status_history.select_related('changed_by')[:200]]
        rows.sort(key=lambda r: r['at'], reverse=True)
        return Response(rows[:300])

    @action(detail=True, methods=['get'])
    def risk(self, request, pk=None):
        from apps.maintenance.models import MaintenanceRiskAssessment
        from apps.maintenance.risk import assess_equipment
        eq = self.get_object()
        if request.query_params.get('refresh'):
            assess_equipment(eq)
        rows = MaintenanceRiskAssessment.objects.filter(equipment=eq)[:30]
        return Response([{'id': r.pk, 'score': r.score, 'level': r.level, 'factors': r.factors, 'model_version': r.model_version, 'created_at': r.created_at,
                          'note': 'Transparent rule-based score, not machine learning.' if r.ml_score is None else 'Includes an experimental trained model.'} for r in rows])


class ScanView(APIView):
    """What happens when someone scans a QR sticker. The token is the only key; internal ids never appear in a QR."""
    permission_classes = [AllowAny]
    throttle_scope = 'public'

    SAFETY_BY_STATUS = {
        'operational': 'No known problems. Check the machine before use and report anything unusual.',
        'maintenance_required': 'Maintenance is due. Use with care and report anything unusual.',
        'complaint_received': 'A problem was reported and is waiting for inspection. Use with care or choose another machine.',
        'under_inspection': 'Maintenance is inspecting this machine. Do not use it.',
        'under_repair': 'This machine is being repaired. Do not use it.',
        'awaiting_parts': 'This machine is waiting for a spare part. Do not use it.',
        'verification_pending': 'Repair finished. A safety check is still pending, so do not use it yet.',
        'unavailable': 'Out of use for safety. Do not use it.',
        'retired': 'This machine has been retired.',
    }

    def _safety_block(self, eq, user):
        """Public safety guidance, a plain-language maintenance status and, for signed-in users, whether they already reported this machine. No staff detail."""
        from apps.maintenance.models import Complaint, MaintenanceHistory, MaintenanceTask
        open_task = eq.tasks.filter(status__in=MaintenanceTask.OPEN_STATES).order_by('-created_at').first()
        last_done = eq.maintenance_history.filter(kind__in=('repair', 'preventive')).first()
        out = {'safety_info': self.SAFETY_BY_STATUS.get(eq.status, ''),
               'maintenance_status': ('Repair in progress' if open_task else ('Complaint being handled' if eq.status in ('complaint_received', 'under_inspection') else 'No open work')),
               'expected_back': open_task.eta_at if open_task and open_task.eta_at else None,
               'last_serviced': last_done.occurred_at if last_done else None,
               'open_reports': Complaint.objects.filter(equipment=eq, status__in=('open', 'in_review')).count()}
        if user is not None:
            mine = Complaint.objects.filter(equipment=eq, reporter=user, status__in=('open', 'in_review')).first()
            out['my_open_complaint'] = mine.complaint_id if mine else None
        return out

    not_found = 'This QR code is not recognised. It may have been replaced. Ask the front desk.'

    def find(self, key):
        return Equipment.objects.filter(qr_token=key).first()

    def get(self, request, token=None, code=None):
        eq = self.find(token if token is not None else code)
        if eq is None:
            raise NotFound(self.not_found)
        user = request.user if request.user.is_authenticated else None
        data = {'code': eq.code, 'name': eq.name, 'equipment_type': eq.get_equipment_type_display(), 'location': eq.location, 'status': eq.status,
                'status_label': STATUS_LABELS[eq.status], 'availability': eq.availability, 'status_changed_at': eq.status_changed_at,
                'photo': request.build_absolute_uri(eq.photo.url) if eq.photo else None, 'viewer_role': user.role if user else None,
                'can_report': bool(user and user.role in (Role.CLIENT, Role.TRAINER)) and eq.status != 'retired', 'can_log_usage': bool(user and user.role in (Role.CLIENT, Role.TRAINER)),
                'login_required_for_actions': user is None}
        data.update(self._safety_block(eq, user))
        if eq.availability != 'available':
            data['notice'] = ('This machine is out of use right now. Please pick another machine or ask a trainer for an alternative.' if eq.availability == 'unavailable'
                              else 'Maintenance has flagged this machine. It can be used, but report anything unusual.')
        if user and user.role in STAFF:
            from apps.maintenance.models import MaintenanceRiskAssessment
            risk = MaintenanceRiskAssessment.objects.filter(equipment=eq).first()
            data.update({'id': eq.pk, 'brand': eq.brand, 'model_number': eq.model_number, 'serial_number': eq.serial_number, 'can_change_status': True, 'backup_code': eq.backup_code,
                         'open_tasks': list(eq.tasks.filter(status__in=['open', 'assigned', 'in_progress', 'awaiting_parts', 'awaiting_approval', 'awaiting_verification']).values('id', 'title', 'status', 'priority')),
                         'recent_history': [{'at': h.occurred_at, 'type': h.kind, 'summary': h.summary} for h in eq.maintenance_history.all()[:8]],
                         'risk': {'score': risk.score, 'level': risk.level} if risk else None})
        return Response(data)


class ScanCodeView(ScanView):
    """The same page as a QR scan, opened by typing the 5-digit number printed under the QR (for when the camera cannot read it).
    Only 90,000 numbers exist, so this route has its own, stricter rate limit and answers every wrong number the same way."""
    throttle_scope = 'scan_code'
    not_found = 'No machine has this number. Check the 5 digits printed under the QR code, or ask the front desk.'

    def find(self, key):
        return services.find_by_backup_code(key)


class ScanUsageView(APIView):
    permission_classes = [IsClientOrTrainer]
    throttle_scope = 'public'

    def find(self, key):
        return Equipment.objects.filter(qr_token=key).first()

    def post(self, request, token=None, code=None):
        eq = self.find(token if token is not None else code)
        if eq is None:
            raise NotFound('This QR code is not recognised.')
        if eq.availability == 'unavailable':
            return Response({'detail': 'This machine is out of use, so usage cannot be logged.'}, status=status.HTTP_400_BAD_REQUEST)
        s = ScanUsageSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        row = services.log_usage(eq, request.user, s.validated_data['minutes'], source='scan')
        return Response(UsageSerializer(row).data, status=status.HTTP_201_CREATED)


class ScanCodeUsageView(ScanUsageView):
    throttle_scope = 'scan_code'

    def find(self, key):
        return services.find_by_backup_code(key)
