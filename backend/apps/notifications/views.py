from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.audit.services import log as audit
from apps.core.permissions import IsAdmin

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema

from .models import ALWAYS_ON, Notification, NotificationDelivery, NotificationPreference
from .serializers import BroadcastSerializer, DeliverySerializer, NotificationSerializer, PreferenceSerializer
from .services import notify


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    filterset_fields = ['is_read', 'category']

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


class UnreadCountView(APIView):
    def get(self, request):
        return Response({'unread': Notification.objects.filter(user=request.user, is_read=False).count()})


class MarkReadView(APIView):
    def post(self, request, pk):
        updated = Notification.objects.filter(user=request.user, pk=pk).update(is_read=True)
        return Response({'updated': updated}, status=status.HTTP_200_OK if updated else status.HTTP_404_NOT_FOUND)


class MarkAllReadView(APIView):
    def post(self, request):
        n = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({'updated': n})


class BroadcastView(APIView):
    """Admin notification management: send a message to a role or to everyone."""
    permission_classes = [IsAdmin]

    def post(self, request):
        s = BroadcastSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        users = User.objects.filter(is_active=True)
        if d['audience'] != 'all':
            users = users.filter(role=d['audience'])
        made = notify(users, d['title'], d['message'], 'system')
        audit(request.user, 'notification.broadcast', request=request, audience=d['audience'], recipients=len(made), title=d['title'])
        return Response({'sent': len(made)}, status=status.HTTP_201_CREATED)


class SentBroadcastsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        from apps.audit.models import AuditLog
        rows = AuditLog.objects.filter(action='notification.broadcast')[:20]
        return Response([{'at': r.created_at, 'by': r.actor_label, **r.detail} for r in rows])


def _pref_payload(user):
    p = NotificationPreference.objects.filter(user=user).first()
    return {'muted_categories': (p.muted_categories if p else []), 'quiet_start': p.quiet_start.strftime('%H:%M') if p and p.quiet_start else None,
            'quiet_end': p.quiet_end.strftime('%H:%M') if p and p.quiet_end else None, 'push_enabled': p.push_enabled if p else True,
            'categories': [{'value': v, 'label': l, 'locked': v in ALWAYS_ON} for v, l in Notification.Category.choices],
            'note': 'Payment, membership, risk and system notices always arrive. Quiet hours hold back reminders only; they are sent on a later run. Push messages are not available in this version.'}


@extend_schema(request=PreferenceSerializer, responses=OpenApiTypes.OBJECT)
class PreferencesView(APIView):
    """Each person controls their own notifications. Nobody can change another person's settings."""

    def get(self, request):
        return Response(_pref_payload(request.user))

    def put(self, request):
        s = PreferenceSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        p, _ = NotificationPreference.objects.get_or_create(user=request.user)
        for k, v in s.validated_data.items():
            setattr(p, k, v)
        p.save()
        return Response(_pref_payload(request.user))


class DeliveryLogView(generics.ListAPIView):
    serializer_class = DeliverySerializer
    filterset_fields = ['outcome', 'category']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return NotificationDelivery.objects.none()
        return NotificationDelivery.objects.filter(user=self.request.user)
