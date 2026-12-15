from rest_framework import generics
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsAdmin

from . import services
from .models import AuditLog, SystemSetting
from .serializers import AuditLogSerializer, SettingUpdateSerializer


class AuditLogListView(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AuditLogSerializer
    search_fields = ['actor_label', 'action', 'target_type', 'target_id']
    filterset_fields = ['action', 'target_type']
    ordering_fields = ['created_at']

    def get_queryset(self):
        qs = AuditLog.objects.all()
        since = self.request.query_params.get('since')
        if since:
            qs = qs.filter(created_at__gte=since)
        return qs


class SettingsView(APIView):
    """All system settings with their defaults."""
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(services.all_settings())


class SettingDetailView(APIView):
    """One setting: read it, or change it (every change is written to the audit log)."""
    permission_classes = [IsAdmin]

    def get(self, request, key):
        row = next((r for r in services.all_settings() if r['key'] == key), None)
        if row is None:
            raise NotFound('There is no setting with that name.')
        return Response(row)

    def patch(self, request, key):
        s = SettingUpdateSerializer(data=request.data, context={'key': key})
        s.is_valid(raise_exception=True)
        row, _ = SystemSetting.objects.update_or_create(
            key=key, defaults={'value': s.validated_data['value'], 'updated_by': request.user,
                               'description': services.DEFAULT_SETTINGS[key][1]})
        services.log(request.user, 'setting.changed', ('SystemSetting', key), request, value=row.value)
        return Response({'key': key, 'value': row.value})
