from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.core.permissions import role_permission

from . import services
from .serializers import (AssignInputSerializer, HomeAssignmentSerializer, HomeExerciseSerializer, SaveSessionSerializer, HomeSessionDetailSerializer, HomeSessionSerializer,
                          SettingsInputSerializer)

IsClient = role_permission(Role.CLIENT)
IsTrainer = role_permission(Role.TRAINER)
IsClientTrainer = role_permission(Role.CLIENT, Role.TRAINER)


class ExercisesView(APIView):
    permission_classes = [IsClientTrainer]

    @extend_schema(responses=HomeExerciseSerializer(many=True), summary='Home exercises',
                   description='The exercises the camera can follow, with instructions and the reference angles used for counting and feedback.')
    def get(self, request):
        return Response(HomeExerciseSerializer(services.exercises(), many=True).data)


class OverviewView(APIView):
    permission_classes = [IsClient]

    @extend_schema(responses={200: dict}, summary='Flexoryn Home dashboard',
                   description='The member\'s settings, totals, assigned exercises and latest sessions. Only the member can read this.')
    def get(self, request):
        client = services.client_of(request.user)
        return Response({'settings': services.settings_data(client), 'stats': services.stats(client),
                         'assignments': HomeAssignmentSerializer(services.assignments_for_client(client), many=True).data,
                         'recent': HomeSessionSerializer(services.sessions_for(client, 8), many=True).data})


class SettingsView(APIView):
    permission_classes = [IsClient]

    @extend_schema(responses={200: dict}, summary='Camera and sharing settings')
    def get(self, request):
        return Response(services.settings_data(services.client_of(request.user)))

    @extend_schema(request=SettingsInputSerializer, responses={200: dict}, summary='Choose whether your trainer sees your home workout summaries')
    def patch(self, request):
        s = SettingsInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(services.update_settings(request.user, services.client_of(request.user), s.validated_data['share_with_trainer'], request))


class ConsentView(APIView):
    permission_classes = [IsClient]

    @extend_schema(request=None, responses={200: dict}, summary='Accept the camera notice')
    def post(self, request):
        return Response(services.accept_consent(request.user, services.client_of(request.user), request))

    @extend_schema(responses={200: dict}, summary='Withdraw camera consent')
    def delete(self, request):
        return Response(services.withdraw_consent(request.user, services.client_of(request.user), request))


class SessionsView(APIView):
    permission_classes = [IsClient]

    def get_throttles(self):
        if self.request.method == 'POST':
            self.throttle_scope = 'home_workout'
            return [ScopedRateThrottle()]
        return []

    @extend_schema(responses=HomeSessionSerializer(many=True), summary='My home workouts')
    def get(self, request):
        return Response(HomeSessionSerializer(services.sessions_for(services.client_of(request.user)), many=True).data)

    @extend_schema(request=SaveSessionSerializer, responses={201: HomeSessionDetailSerializer}, summary='Save a finished home workout',
                   description='Stores the summary only: repetition records (deepest angle, time, flagged conditions) and the feedback worked out from them. Camera sessions need the camera notice accepted first.')
    def post(self, request):
        s = SaveSessionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        session = services.save_session(request.user, services.client_of(request.user), s.validated_data, request)
        session = services.session_for(session.client, session.pk)
        return Response(HomeSessionDetailSerializer(session).data, status=status.HTTP_201_CREATED)


class SessionDetailView(APIView):
    permission_classes = [IsClient]

    @extend_schema(responses=HomeSessionDetailSerializer, summary='One home workout with every repetition')
    def get(self, request, pk):
        return Response(HomeSessionDetailSerializer(services.session_for(services.client_of(request.user), pk)).data)

    @extend_schema(responses={204: None}, summary='Delete one of my home workouts')
    def delete(self, request, pk):
        services.delete_session(request.user, services.client_of(request.user), pk, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssignmentsView(APIView):
    permission_classes = [IsClientTrainer]

    @extend_schema(responses=HomeAssignmentSerializer(many=True), summary='Exercises assigned to me (members)')
    def get(self, request):
        if request.user.role != Role.CLIENT:
            return Response([])
        return Response(HomeAssignmentSerializer(services.assignments_for_client(services.client_of(request.user)), many=True).data)

    @extend_schema(request=AssignInputSerializer, responses={201: HomeAssignmentSerializer}, summary='Assign a home exercise to one of your clients (trainers)')
    def post(self, request):
        if request.user.role != Role.TRAINER:
            return Response({'detail': 'Only a trainer can assign exercises.'}, status=status.HTTP_403_FORBIDDEN)
        s = AssignInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = dict(s.validated_data)
        a = services.assign(request.user, d.pop('client'), d, request)
        return Response(HomeAssignmentSerializer(a).data, status=status.HTTP_201_CREATED)


class AssignmentDetailView(APIView):
    permission_classes = [IsTrainer]

    @extend_schema(responses={204: None}, summary='Cancel an assignment')
    def delete(self, request, pk):
        services.cancel_assignment(request.user, pk, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TrainerClientView(APIView):
    permission_classes = [IsTrainer]

    @extend_schema(parameters=[OpenApiParameter('client', int, required=True)], responses={200: dict}, summary='A client\'s home workouts (trainers)',
                   description='Assignments are always shown. Sessions and totals are shown only while the member allows sharing; otherwise `shared` is false.')
    def get(self, request):
        client, shared, assignments, sessions, stats = services.trainer_overview(request.user, request.query_params.get('client'))
        return Response({'client': client.pk, 'name': client.user.full_name, 'shared': shared, 'stats': stats,
                         'assignments': HomeAssignmentSerializer(assignments, many=True).data, 'sessions': HomeSessionSerializer(sessions, many=True).data})
