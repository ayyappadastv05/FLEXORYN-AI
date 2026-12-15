from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import ClientFeedback, ClientProfile, Role, TrainerAvailability, TrainerSession
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.params import client_param
from apps.core.permissions import IsAdmin, IsClient, IsTrainer, IsTrainerOrAdmin, role_permission
from apps.core.utils import today
from apps.equipment import services as equipment_services
from apps.notifications.services import notify

from . import adaptation, plans
from .models import (AdaptationProposal, BodyMeasurement, Exercise, ExerciseAlternative, RecoveryRecord, WorkoutExercise, WorkoutPlan, WorkoutProgress)
from .recovery import guidance_for
from .serializers import (AdaptationDecisionSerializer, AdaptationSerializer, AlternativeSerializer, AvailabilitySerializer, DraftSerializer, ExerciseSerializer,
                          FeedbackSerializer, MeasurementSerializer, PlanCreateSerializer, PlanItemSerializer, PlanListSerializer, PlanSerializer, ProgressSerializer,
                          RecoverySerializer, RevisionSerializer, SessionSerializer)

IsMember = role_permission(Role.CLIENT, Role.TRAINER, Role.ADMIN)
IsClientOrTrainerOnly = role_permission(Role.CLIENT, Role.TRAINER)


def visible_clients(user):
    """Which client profiles this user is allowed to see workout data for."""
    qs = ClientProfile.objects.select_related('user', 'assigned_trainer__user')
    if user.role == Role.CLIENT:
        return qs.filter(user=user)
    if user.role == Role.TRAINER:
        return qs.filter(assigned_trainer__user=user)
    if user.role == Role.ADMIN:
        return qs
    return qs.none()


def consented_clients(user):
    """Recovery and body measurements: the client always, a trainer only with the client's consent, nobody else."""
    qs = ClientProfile.objects.select_related('user')
    if user.role == Role.CLIENT:
        return qs.filter(user=user)
    if user.role == Role.TRAINER:
        return qs.filter(assigned_trainer__user=user, share_measurements=True)
    return qs.none()


# ------------------------------------------------------------------------------------------------ exercises

class ExerciseViewSet(viewsets.ModelViewSet):
    serializer_class = ExerciseSerializer
    filterset_fields = ['muscle_group', 'equipment_type', 'difficulty', 'is_active']
    search_fields = ['name', 'description']
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'alternatives'):
            return [IsMember()]
        return [IsAdmin()] if self.action == 'destroy' else [IsTrainerOrAdmin()]

    def get_queryset(self):
        qs = Exercise.objects.all()
        if self.request.user.role == Role.CLIENT or self.request.query_params.get('active'):
            qs = qs.filter(is_active=True)
        if self.request.query_params.get('available'):
            qs = qs.filter(equipment_type__in=['bodyweight', *plans.usable_equipment_types()])
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['usable_types'] = plans.usable_equipment_types()
        return ctx

    def perform_create(self, serializer):
        audit(self.request.user, 'exercise.created', serializer.save(), self.request)

    def perform_update(self, serializer):
        audit(self.request.user, 'exercise.updated', serializer.save(), self.request, fields=sorted(serializer.validated_data))

    def perform_destroy(self, instance):
        if instance.plan_items.exists() or instance.progress.exists():
            instance.is_active = False
            instance.save()
        else:
            instance.delete()
        audit(self.request.user, 'exercise.removed', instance, self.request)

    @action(detail=True, methods=['get'])
    def alternatives(self, request, pk=None):
        """Alternatives someone can use right now: curated relations, available equipment, and safe for the client's restrictions."""
        ex = self.get_object()
        client = None
        if request.user.role == Role.CLIENT:
            client = request.user.client_profile
        elif request.query_params.get('client'):
            client = visible_clients(request.user).filter(pk=client_param(request)).first()
        usable = plans.usable_equipment_types()
        rows = []
        for rel in ex.alternatives.select_related('alternative'):
            alt = rel.alternative
            if not alt.is_active or not plans.exercise_available(alt, usable) or (client and plans.restriction_conflicts(alt, client)):
                continue
            rows.append({'id': alt.pk, 'name': alt.name, 'equipment': alt.get_equipment_type_display(), 'muscle_group': alt.get_muscle_group_display(), 'rationale': rel.rationale,
                         'instructions': alt.instructions})
        return Response(rows)


class AlternativeViewSet(viewsets.ModelViewSet):
    permission_classes = [IsTrainerOrAdmin]
    serializer_class = AlternativeSerializer
    queryset = ExerciseAlternative.objects.select_related('exercise', 'alternative')
    filterset_fields = ['exercise']
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def perform_create(self, serializer):
        audit(self.request.user, 'exercise_alternative.created', serializer.save(), self.request)

    def perform_update(self, serializer):
        audit(self.request.user, 'exercise_alternative.updated', serializer.save(), self.request, fields=sorted(serializer.validated_data))

    def perform_destroy(self, instance):
        pk = instance.pk
        instance.delete()
        audit(self.request.user, 'exercise_alternative.removed', ('ExerciseAlternative', pk), self.request)


# ------------------------------------------------------------------------------------------------ plans

class PlanViewSet(viewsets.ModelViewSet):
    filterset_fields = ['client', 'status']
    search_fields = ['title', 'client__user__full_name']
    http_method_names = ['get', 'post', 'patch', 'head', 'options', 'delete']

    def get_permissions(self):
        return [IsMember()] if self.action in ('list', 'retrieve', 'revisions') else [IsTrainerOrAdmin()]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return WorkoutPlan.objects.none()
        u = self.request.user
        qs = WorkoutPlan.objects.select_related('client__user', 'client__assigned_trainer__user', 'trainer__user').prefetch_related('items__exercise', 'items__original_exercise')
        if u.role == Role.CLIENT:
            return qs.filter(client__user=u).exclude(status='draft')
        if u.role == Role.TRAINER:
            return qs.filter(client__assigned_trainer__user=u)
        return qs

    def get_serializer_class(self):
        return PlanListSerializer if self.action == 'list' else PlanSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['usable_types'] = plans.usable_equipment_types()
        return ctx

    def create(self, request, *args, **kwargs):
        s = PlanCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        plan = plans.create_plan(request.user, d['client'], d['title'], d.get('goal'), d.get('level'), d.get('notes', ''), d.get('start_date'), d.get('end_date'), d['items'], request=request)
        return Response(self.get_serializer(plan).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        plan = self.get_object()
        allowed = {'title', 'notes', 'start_date', 'end_date', 'goal', 'level'}
        if not set(request.data) <= allowed:
            raise ServiceError(f'You can only change: {", ".join(sorted(allowed))}. Use the items endpoints for exercises.')
        s = PlanSerializer(plan, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        plans.change_plan(plan, request.user, 'Plan details were edited', request)
        return Response(self.get_serializer(plan).data)

    def destroy(self, request, *args, **kwargs):
        plan = self.get_object()
        if plan.status != WorkoutPlan.Status.DRAFT:
            raise ServiceError('Only drafts can be deleted. Archive an active plan instead so the history is kept.')
        audit(request.user, 'plan.deleted', plan, request)
        plan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['post'], url_path='generate-draft')
    def generate_draft(self, request):
        s = DraftSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        client = s.validated_data['client']
        if request.user.role == Role.TRAINER and (client.assigned_trainer is None or client.assigned_trainer.user_id != request.user.pk):
            raise ServiceError('You can only draft plans for your own clients.', 403)
        items = plans.build_draft(client, s.validated_data['days_per_week'])
        plan = plans.create_plan(request.user, client, f'{client.get_goal_display()} plan ({s.validated_data["days_per_week"]} days)', items=items, ai_generated=True,
                                 notes='Drafted from the exercise library using the client goal, level, restrictions and equipment that is working today. Review before activating.', request=request)
        return Response(self.get_serializer(plan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        return Response(self.get_serializer(plans.activate_plan(request.user, self.get_object(), request)).data)

    @action(detail=True, methods=['post'])
    def archive(self, request, pk=None):
        plan = self.get_object()
        plan.status = WorkoutPlan.Status.ARCHIVED
        plan.save(update_fields=['status', 'updated_at'])
        audit(request.user, 'plan.archived', plan, request)
        return Response(self.get_serializer(plan).data)

    @action(detail=True, methods=['get'])
    def revisions(self, request, pk=None):
        plan = self.get_object()
        rows = plan.revisions.select_related('changed_by')
        data = RevisionSerializer(rows, many=True).data
        if request.user.role == Role.CLIENT:
            for r in data:
                r.pop('snapshot')  # clients see what changed and why, trainers see the full snapshots
        return Response(data)

    @action(detail=True, methods=['post'], url_path='restore-original')
    def restore_original(self, request, pk=None):
        restored = adaptation.restore_original_exercises(request.user, self.get_object(), request)
        return Response({'restored': restored})

    @action(detail=True, methods=['post'], url_path='items')
    def add_item(self, request, pk=None):
        plan = self.get_object()
        s = PlanItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        item = plans.add_item(plan, d['exercise'], d['day'], d.get('order', 99), d.get('sets', 3), d.get('reps', '10'), d.get('weight_kg'), d.get('rest_seconds', 60), d.get('notes', ''), user=request.user)
        audit(request.user, 'plan.item_added', plan, request, exercise=d['exercise'].name)
        return Response(PlanItemSerializer(item, context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch', 'delete'], url_path=r'items/(?P<item_id>\d+)')
    def item(self, request, pk=None, item_id=None):
        plan = self.get_object()
        item = plan.items.filter(pk=item_id).first()
        if item is None:
            return Response({'detail': 'That exercise is not in this plan.'}, status=status.HTTP_404_NOT_FOUND)
        if request.method == 'DELETE':
            name = item.exercise.name
            item.delete()
            plans.change_plan(plan, request.user, f'Removed {name}', request)
            return Response(status=status.HTTP_204_NO_CONTENT)
        s = PlanItemSerializer(item, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        if 'exercise' in s.validated_data:
            plans.check_exercise_for_client(s.validated_data['exercise'], plan.client)
        s.save()
        plans.change_plan(plan, request.user, f'Updated {item.exercise.name}', request)
        return Response(PlanItemSerializer(item, context=self.get_serializer_context()).data)


# ------------------------------------------------------------------------------------------------ progress, recovery, measurements

class ProgressViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = ProgressSerializer
    filterset_fields = ['client', 'exercise', 'logged_on', 'completed']
    ordering_fields = ['logged_on']

    def get_permissions(self):
        return [IsClient()] if self.action in ('create', 'destroy') else [IsMember()]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return WorkoutProgress.objects.none()
        return WorkoutProgress.objects.filter(client__in=visible_clients(self.request.user)).select_related('exercise', 'client__user')

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.is_authenticated and self.request.user.role == Role.CLIENT:
            ctx['client'] = self.request.user.client_profile
        return ctx

    def perform_create(self, serializer):
        row = serializer.save(client=self.request.user.client_profile)
        if row.equipment_id and row.duration_minutes:
            equipment_services.log_usage(row.equipment, self.request.user, row.duration_minutes, row.logged_on, 'workout')

    @action(detail=False, methods=['get'])
    def summary(self, request):
        clients = visible_clients(request.user)
        cid = client_param(request)
        if request.user.role != Role.CLIENT and not cid:
            return Response({'detail': 'Choose a client.'}, status=status.HTTP_400_BAD_REQUEST)
        client = clients.filter(pk=cid).first() if cid else clients.first()
        if client is None:
            return Response({'detail': 'Client not found.'}, status=status.HTTP_404_NOT_FOUND)
        since = today() - timedelta(days=29)
        rows = WorkoutProgress.objects.filter(client=client, logged_on__gte=since)
        days = sorted(set(rows.values_list('logged_on', flat=True)))
        streak, cursor = 0, today()
        day_set = set(days)
        if cursor not in day_set:
            cursor -= timedelta(days=1)
        while cursor in day_set:
            streak += 1
            cursor -= timedelta(days=1)
        volume = sum(float(r.weight_kg or 0) * r.sets_done * r.reps_done for r in rows)
        plan = WorkoutPlan.objects.filter(client=client, status='active').first()
        planned = plan.items.values('day').distinct().count() if plan else 0
        return Response({'client': client.pk, 'active_days_30': len(days), 'exercises_logged_30': rows.count(), 'streak_days': streak, 'volume_kg_30': round(volume),
                         'by_day': [{'date': d, 'count': rows.filter(logged_on=d).count()} for d in days], 'planned_days_per_week': planned,
                         'top_exercises': list(rows.values('exercise__name').annotate(n=Count('id')).order_by('-n')[:5].values('exercise__name', 'n'))})


class _ConsentOwned(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    model = None

    def get_permissions(self):
        # 'today' is a member-only action; without this a trainer reached it and crashed (no member profile)
        return [IsClient()] if self.action in ('create', 'update', 'destroy', 'today') else [IsClientOrTrainerOnly()]

    def get_queryset(self):
        return self.model.objects.filter(client__in=consented_clients(self.request.user)).select_related('client__user')


class RecoveryViewSet(mixins.CreateModelMixin, _ConsentOwned):
    model = RecoveryRecord
    serializer_class = RecoverySerializer
    filterset_fields = ['client', 'recorded_on']

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        client = request.user.client_profile
        row, created = RecoveryRecord.objects.update_or_create(client=client, recorded_on=s.validated_data['recorded_on'],
                                                               defaults={k: v for k, v in s.validated_data.items() if k != 'recorded_on'})
        return Response(self.get_serializer(row).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=False, methods=['get'], permission_classes=[IsClient])
    def today(self, request):
        row = RecoveryRecord.objects.filter(client=request.user.client_profile, recorded_on=today()).first()
        if row is None:
            return Response({'recorded': False, 'message': 'Log how you slept and feel today to get recovery guidance.'})
        return Response({'recorded': True, **self.get_serializer(row).data})


class MeasurementViewSet(mixins.CreateModelMixin, _ConsentOwned):
    model = BodyMeasurement
    serializer_class = MeasurementSerializer
    filterset_fields = ['client']

    def perform_create(self, serializer):
        row = serializer.save(client=self.request.user.client_profile)
        # keep the profile's latest weight in sync so BMI and goal views stay current
        if row.weight_kg:
            cp = self.request.user.client_profile
            cp.weight_kg = row.weight_kg
            cp.save(update_fields=['weight_kg', 'updated_at'])

    @action(detail=False, methods=['get'], permission_classes=[IsClientOrTrainerOnly])
    def trend(self, request):
        rows = list(self.get_queryset().order_by('measured_on')[:120])
        pts = [{'date': r.measured_on, 'weight_kg': r.weight_kg, 'waist_cm': r.waist_cm} for r in rows]
        change = None
        weights = [float(r.weight_kg) for r in rows if r.weight_kg is not None]
        if len(weights) >= 2:
            change = round(weights[-1] - weights[0], 1)
        return Response({'points': pts, 'weight_change_kg': change})


# ------------------------------------------------------------------------------------------------ adaptation proposals

class AdaptationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsTrainerOrAdmin]
    serializer_class = AdaptationSerializer
    filterset_fields = ['status', 'equipment', 'plan']

    def get_queryset(self):
        qs = AdaptationProposal.objects.select_related('equipment', 'plan__client__user', 'plan__client__assigned_trainer__user', 'decided_by').prefetch_related('items')
        if self.request.user.role == Role.TRAINER:
            qs = qs.filter(plan__client__assigned_trainer__user=self.request.user)
        return qs

    @action(detail=True, methods=['post'])
    def decide(self, request, pk=None):
        s = AdaptationDecisionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        proposal = adaptation.decide(request.user, self.get_object(), d['decision'], [dict(i) for i in d.get('items', [])], d.get('note', ''), request)
        return Response(self.get_serializer(AdaptationProposal.objects.get(pk=proposal.pk)).data)


# ------------------------------------------------------------------------------------------------ trainer scheduling and feedback

class AvailabilityViewSet(viewsets.ModelViewSet):
    serializer_class = AvailabilitySerializer
    filterset_fields = ['trainer', 'weekday']
    pagination_class = None
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_permissions(self):
        return [IsMember()] if self.action in ('list', 'retrieve') else [IsTrainer()]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return TrainerAvailability.objects.none()
        u = self.request.user
        qs = TrainerAvailability.objects.select_related('trainer__user')
        if u.role == Role.TRAINER:
            return qs.filter(trainer__user=u)
        if u.role == Role.CLIENT:
            return qs.filter(trainer__clients__user=u)  # only the client's own trainer
        return qs

    def perform_create(self, serializer):
        serializer.save(trainer=self.request.user.trainer_profile)


class SessionViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = SessionSerializer
    permission_classes = [IsMember]
    filterset_fields = ['status', 'client', 'trainer']

    def get_queryset(self):
        u = self.request.user
        qs = TrainerSession.objects.select_related('trainer__user', 'client__user')
        if u.role == Role.TRAINER:
            return qs.filter(trainer__user=u)
        if u.role == Role.CLIENT:
            return qs.filter(client__user=u)
        return qs

    def create(self, request, *args, **kwargs):
        u = request.user
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if u.role == Role.CLIENT:
            client = u.client_profile
            trainer = client.assigned_trainer
            if trainer is None:
                raise ServiceError('You do not have a trainer yet. Ask the front desk to assign one.')
        elif u.role == Role.TRAINER:
            trainer = u.trainer_profile
            client = d.get('client')
            if client is None or client.assigned_trainer_id != trainer.pk:
                raise ServiceError('Choose one of your own clients.', 403)
        else:
            raise ServiceError('Only a client or their trainer can book a session.', 403)
        clash = TrainerSession.objects.filter(trainer=trainer, status='scheduled', starts_at__lt=d['ends_at'], ends_at__gt=d['starts_at']).exists()
        if clash:
            raise ServiceError('The trainer already has a session at that time. Please pick another slot.')
        window = TrainerAvailability.objects.filter(trainer=trainer)
        if window.exists():
            local = timezone.localtime(d['starts_at'])
            local_end = timezone.localtime(d['ends_at'])
            if not window.filter(weekday=local.weekday(), start_time__lte=local.time(), end_time__gte=local_end.time()).exists():
                raise ServiceError('That time is outside the trainer\'s available hours.')
        session = TrainerSession.objects.create(trainer=trainer, client=client, title=d.get('title', 'Training session'), starts_at=d['starts_at'], ends_at=d['ends_at'], notes=d.get('notes', ''))
        other = trainer.user if u.role == Role.CLIENT else client.user
        notify(other, 'New session booked', f'{u.full_name} booked "{session.title}" on {timezone.localtime(session.starts_at):%d %b at %I:%M %p}.', 'workout', f'/{other.role}/sessions')
        audit(u, 'session.booked', session, request)
        return Response(self.get_serializer(session).data, status=status.HTTP_201_CREATED)

    def _transition(self, request, to, allowed_roles):
        session = self.get_object()
        if request.user.role not in allowed_roles:
            raise ServiceError('You cannot do this.', 403)
        if session.status != 'scheduled':
            raise ServiceError(f'This session is already {session.status}.')
        session.status = to
        session.save(update_fields=['status', 'updated_at'])
        other = session.client.user if request.user.role != Role.CLIENT else session.trainer.user
        notify(other, f'Session {to}', f'"{session.title}" on {timezone.localtime(session.starts_at):%d %b at %I:%M %p} is {to}.', 'workout', f'/{other.role}/sessions')
        audit(request.user, f'session.{to}', session, request)
        return Response(self.get_serializer(session).data)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        return self._transition(request, 'cancelled', (Role.CLIENT, Role.TRAINER, Role.ADMIN))

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        return self._transition(request, 'completed', (Role.TRAINER, Role.ADMIN))


class FeedbackViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = FeedbackSerializer
    permission_classes = [IsMember]
    filterset_fields = ['trainer']

    def get_queryset(self):
        u = self.request.user
        qs = ClientFeedback.objects.select_related('trainer__user', 'client__user')
        if u.role == Role.TRAINER:
            return qs.filter(trainer__user=u)
        if u.role == Role.CLIENT:
            return qs.filter(client__user=u)
        return qs

    def create(self, request, *args, **kwargs):
        if request.user.role != Role.CLIENT:
            raise ServiceError('Only clients leave feedback.', 403)
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        client = request.user.client_profile
        if client.assigned_trainer is None:
            raise ServiceError('You do not have a trainer to rate yet.')
        if ClientFeedback.objects.filter(client=client, trainer=client.assigned_trainer, created_at__gte=timezone.now() - timedelta(days=1)).exists():
            raise ServiceError('You already sent feedback today. Thank you.')
        fb = ClientFeedback.objects.create(client=client, trainer=client.assigned_trainer, rating=s.validated_data['rating'], comment=s.validated_data.get('comment', ''))
        notify(client.assigned_trainer.user, 'New client feedback', f'You received a {fb.rating} star rating.', 'workout', '/trainer/feedback')
        return Response(self.get_serializer(fb).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def summary(self, request):
        qs = self.get_queryset()
        agg = qs.aggregate(avg=Avg('rating'), n=Count('id'))
        return Response({'average': round(agg['avg'], 2) if agg['avg'] else None, 'count': agg['n'],
                         'distribution': {str(i): qs.filter(rating=i).count() for i in range(1, 6)}})
