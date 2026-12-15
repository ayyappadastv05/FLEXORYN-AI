from datetime import date

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.permissions import IsAdmin, IsAnyRole, IsClient, IsMaintenance, IsMaintenanceOrAdmin, IsTrainer, IsTrainerOrAdmin

from . import reports, services


class ClientAnalyticsView(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        return Response(services.client_dashboard(request.user.client_profile))


class TrainerAnalyticsView(APIView):
    permission_classes = [IsTrainer]

    def get(self, request):
        return Response(services.trainer_dashboard(request.user.trainer_profile))


class MaintenanceAnalyticsView(APIView):
    permission_classes = [IsMaintenanceOrAdmin]

    def get(self, request):
        return Response(services.maintenance_dashboard())


class AdminAnalyticsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(services.admin_dashboard())


class InsightsView(APIView):
    """Role-appropriate findings computed from real data. Observations, not predictions."""
    permission_classes = [IsTrainerOrAdmin | IsMaintenance]

    def get(self, request):
        trainer = request.user.trainer_profile if request.user.role == 'trainer' else None
        return Response({'insights': services.insights(request.user.role, trainer),
                         'note': 'Computed from your records with fixed rules. These are observations, not AI predictions.'})


class WorkflowView(APIView):
    permission_classes = [IsMaintenanceOrAdmin]

    def get(self, request):
        return Response(services.workflow_monitor())


def _parse(value, name):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ServiceError(f'{name} must look like 2026-11-30.')


class ReportView(APIView):
    permission_classes = [IsMaintenanceOrAdmin]
    throttle_scope = 'public'

    def get(self, request, name):
        if name not in reports.REPORTS:
            raise NotFound('Unknown report.')
        fn, roles = reports.REPORTS[name]
        if request.user.role not in roles:
            raise PermissionDenied('Your role cannot export this report.')
        start, end = _parse(request.query_params.get('from'), 'from'), _parse(request.query_params.get('to'), 'to')
        data = reports.build_csv(name, start, end)
        audit(request.user, 'report.exported', request=request, report=name, rows=data.count('\n') - 1)
        resp = HttpResponse(data, content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = f'attachment; filename="flexoryn-{name}.csv"'
        return resp


class ReportListView(APIView):
    permission_classes = [IsMaintenanceOrAdmin]

    def get(self, request):
        return Response([{'name': n, 'url': f'/api/reports/{n}/'} for n, (_, roles) in reports.REPORTS.items() if request.user.role in roles])


@extend_schema(responses=OpenApiTypes.OBJECT)
class DowntimeView(APIView):
    """Availability, mean time to repair and repeat faults, measured from recorded status changes."""
    permission_classes = [IsMaintenanceOrAdmin]

    def get(self, request):
        days = request.query_params.get('days', '90')
        days = int(days) if days.isdigit() and 7 <= int(days) <= 365 else 90
        from apps.equipment import downtime
        return Response(downtime.report(days))
