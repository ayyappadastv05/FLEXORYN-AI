import io
from datetime import timedelta

import qrcode
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ClientProfile, Role
from apps.core.permissions import IsAdmin, IsClient, IsTrainerOrAdmin, role_permission
from apps.core.utils import today

from . import services
from .models import AttendanceEvent
from .serializers import AttendanceEventSerializer, ManualCheckInSerializer, ScanSerializer

IsClientTrainerAdmin = role_permission(Role.CLIENT, Role.TRAINER, Role.ADMIN)


def _png(url):
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=3)
    q.add_data(url)
    q.make(fit=True)
    buf = io.BytesIO()
    q.make_image(fill_color='#000000', back_color='#c3f400').save(buf, format='PNG')
    return buf.getvalue()


def _member_view(member, request, days=30):
    events = AttendanceEvent.objects.filter(member=member).select_related('member__user', 'gate')[:60]
    open_ = services.open_session(member)
    return {'member_code': member.member_code, 'member_name': member.user.full_name, 'inside': AttendanceEventSerializer(open_).data if open_ else None,
            'summary': services.summary(member, days), 'history': AttendanceEventSerializer(events, many=True).data}


@extend_schema(responses=OpenApiTypes.OBJECT)
class MyAttendanceView(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        days = 7 if request.query_params.get('period') == 'week' else 90 if request.query_params.get('period') == 'quarter' else 30
        return Response(_member_view(request.user.client_profile, request, days))


@extend_schema(responses=OpenApiTypes.BINARY)
class MemberPassQRView(APIView):
    """The member's own pass: their code as a QR for reception to scan. It cannot check anyone in by itself."""
    permission_classes = [IsClient]

    def get(self, request):
        return HttpResponse(_png(f'FLEXORYN-MEMBER:{request.user.client_profile.member_code}'), content_type='image/png')


@extend_schema(request=ScanSerializer, responses=OpenApiTypes.OBJECT)
class ScanView(APIView):
    permission_classes = [IsClient]
    throttle_scope = 'public'

    def post(self, request):
        s = ScanSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        r = services.scan(request.user, s.validated_data['token'], request)
        return Response({'action': r['action'], 'event': AttendanceEventSerializer(r['event']).data})


@extend_schema(request=None, responses=OpenApiTypes.OBJECT)
class CheckOutView(APIView):
    """A button for members who leave without scanning. Same effect as the exit QR."""
    permission_classes = [IsClient]

    def post(self, request):
        return Response({'action': 'checked_out', 'event': AttendanceEventSerializer(services.check_out(request.user.client_profile, request=request)).data})


@extend_schema(responses=OpenApiTypes.OBJECT)
class GateView(APIView):
    """What the reception screen shows: two short-lived QR codes. They are re-issued by reloading, so a photo goes stale in two minutes."""
    permission_classes = [IsAdmin]

    def get(self, request):
        gate = services.default_gate()
        out = {'gate': gate.name, 'valid_seconds': services.QR_TTL_SECONDS, 'issued_at': timezone.now()}
        for d in ('in', 'out'):
            out[d] = services.make_token(gate, d)
        return Response(out)


@extend_schema(responses=OpenApiTypes.BINARY)
class GateQRView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, direction):
        return HttpResponse(_png(services.checkin_url(services.make_token(services.default_gate(), direction))), content_type='image/png')


@extend_schema(request=ManualCheckInSerializer, responses=OpenApiTypes.OBJECT)
class ManualView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        s = ManualCheckInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        r = services.manual(request.user, s.validated_data['member_code'], s.validated_data['direction'], s.validated_data.get('note', ''), request)
        return Response({'action': r['action'], 'event': AttendanceEventSerializer(r['event']).data})


@extend_schema(responses=OpenApiTypes.OBJECT)
class ClientAttendanceView(APIView):
    """A trainer sees only assigned clients. An admin sees anyone."""
    permission_classes = [IsTrainerOrAdmin]

    def get(self, request, pk):
        member = ClientProfile.objects.select_related('user', 'assigned_trainer__user').filter(pk=pk).first()
        if member is None:
            raise NotFound('Client not found.')
        if request.user.role == Role.TRAINER and (member.assigned_trainer is None or member.assigned_trainer.user_id != request.user.pk):
            raise PermissionDenied('This client is not assigned to you.')
        return Response(_member_view(member, request))


@extend_schema(responses=OpenApiTypes.OBJECT)
class GymSummaryView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        raw = request.query_params.get('days', '14')
        days = int(raw) if raw.isdigit() and 1 <= int(raw) <= 365 else 14
        return Response(services.gym_summary(days))


@extend_schema(responses=OpenApiTypes.OBJECT)
class EventListView(APIView):
    """Raw events for reconciliation. Filter by date range and member code."""
    permission_classes = [IsAdmin]

    def get(self, request):
        qs = AttendanceEvent.objects.select_related('member__user', 'gate')
        if request.query_params.get('date'):
            qs = qs.filter(checked_in_at__date=request.query_params['date'])
        if request.query_params.get('member_code'):
            qs = qs.filter(member__member_code=request.query_params['member_code'].upper())
        return Response(AttendanceEventSerializer(qs[:200], many=True).data)
