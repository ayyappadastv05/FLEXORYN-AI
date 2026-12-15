from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.core.permissions import role_permission

from . import services
from .serializers import ChatMessageSerializer, ReadSerializer, SendSerializer, ThreadSerializer

IsClientTrainer = role_permission(Role.CLIENT, Role.TRAINER)
PAGE = 100


class ThreadsView(APIView):
    permission_classes = [IsClientTrainer]

    @extend_schema(responses=ThreadSerializer(many=True), summary='Conversations',
                   description='A trainer sees one row per assigned client. A member sees one row for their trainer. Admins and technicians have no access.')
    def get(self, request):
        return Response(ThreadSerializer(services.threads(request.user), many=True).data)


class MessagesView(APIView):
    permission_classes = [IsClientTrainer]

    def get_throttles(self):
        if self.request.method == 'POST':   # only sending is limited, so the page can poll for new messages freely
            self.throttle_scope = 'chat'
            return [ScopedRateThrottle()]
        return []

    @extend_schema(parameters=[OpenApiParameter('client', int, description='Trainers: the client whose thread to read.'),
                               OpenApiParameter('after', int, description='Only messages with an id above this (for polling).')],
                   responses=ChatMessageSerializer(many=True), summary='Read a conversation',
                   description='Oldest first, the latest 100 messages. Use `after` to fetch only what is new.')
    def get(self, request):
        client, trainer = services.resolve(request.user, request.query_params.get('client'))
        qs = services.thread_qs(client, trainer)
        after = request.query_params.get('after')
        if after and after.isdigit():
            rows = list(qs.filter(id__gt=int(after))[:PAGE])
        else:
            rows = list(reversed(list(qs.order_by('-id')[:PAGE])))
        return Response({'results': ChatMessageSerializer(rows, many=True, context={'request': request}).data,
                         'counterpart': client.user.full_name if request.user.role == Role.TRAINER else trainer.user.full_name, 'client': client.pk})

    @extend_schema(request=SendSerializer, responses={201: ChatMessageSerializer}, summary='Send a message')
    def post(self, request):
        s = SendSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        client, trainer = services.resolve(request.user, s.validated_data.get('client'))
        msg = services.send(request.user, client, trainer, s.validated_data['body'])
        return Response(ChatMessageSerializer(msg, context={'request': request}).data, status=status.HTTP_201_CREATED)


class ReadView(APIView):
    permission_classes = [IsClientTrainer]

    @extend_schema(request=ReadSerializer, responses={200: dict}, summary='Mark a conversation as read',
                   description='Marks messages sent TO you as read, and clears the matching notification.')
    def post(self, request):
        s = ReadSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        client, trainer = services.resolve(request.user, s.validated_data.get('client'))
        return Response({'marked': services.mark_read(request.user, client, trainer)})


class UnreadView(APIView):
    permission_classes = [IsClientTrainer]

    @extend_schema(responses={200: dict}, summary='Unread message count')
    def get(self, request):
        return Response({'unread': services.unread_for(request.user)})
