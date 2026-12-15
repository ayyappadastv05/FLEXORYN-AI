from django.http import FileResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ClientProfile, Role
from apps.audit.services import log as audit
from apps.core.params import client_param
from apps.core.permissions import role_permission
from apps.core.utils import today
from apps.notifications.services import notify

from . import services
from .models import HydrationLog, MealLog, NutritionPlan, ProgressPhoto
from .serializers import HydrationLogSerializer, MealLogSerializer, NutritionPlanSerializer, ProgressPhotoSerializer

IsClientTrainer = role_permission(Role.CLIENT, Role.TRAINER)
IsAnyMember = role_permission(Role.CLIENT, Role.TRAINER, Role.ADMIN)
IsClientOrTrainer = role_permission(Role.CLIENT, Role.TRAINER)


def assigned_client(user, pk):
    """A trainer may only reach their own clients."""
    c = ClientProfile.objects.select_related('user', 'assigned_trainer__user').filter(pk=pk).first()
    if c is None:
        raise NotFound('Client not found.')
    if user.role == Role.TRAINER and (c.assigned_trainer is None or c.assigned_trainer.user_id != user.pk):
        raise PermissionDenied('This client is not assigned to you.')
    return c


# ---------------------------------------------------------------- progress photos

class ProgressPhotoViewSet(viewsets.ModelViewSet):
    """Private by default. The owner sees their own. An assigned trainer sees them only while the member has photo sharing on. Administrators never do."""
    permission_classes = [IsClientTrainer]
    serializer_class = ProgressPhotoSerializer
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']
    throttle_scope = 'upload'

    def get_throttles(self):
        # Only uploading is rate limited. Opening a gallery fetches one image per photo and must never be throttled.
        from rest_framework.throttling import ScopedRateThrottle
        ts = super().get_throttles()
        return ts if self.action == 'create' else [t for t in ts if not isinstance(t, ScopedRateThrottle)]

    def _owner_only(self):
        if self.request.user.role != Role.CLIENT:
            raise PermissionDenied('Only the member can add, change or delete their photos.')

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return ProgressPhoto.objects.none()
        u = self.request.user
        qs = ProgressPhoto.objects.select_related('client__user')
        if u.role == Role.CLIENT:
            return qs.filter(client__user=u)
        return qs.filter(client__assigned_trainer__user=u, client__share_photos=True)

    def _target(self):
        """Whose photos a list or timeline request is about."""
        u = self.request.user
        if u.role == Role.CLIENT:
            return u.client_profile
        pk = self.request.query_params.get('client')
        if not pk or not str(pk).isdigit():
            raise ValidationError({'client': 'Say which client.'})
        c = assigned_client(u, pk)
        if not c.share_photos:
            raise PermissionDenied('This client has not shared their progress photos with you.')
        return c

    def list(self, request, *args, **kwargs):
        c = self._target()
        return Response(self.get_serializer(ProgressPhoto.objects.filter(client=c), many=True).data)

    def create(self, request, *args, **kwargs):
        self._owner_only()
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        p = services.save_photo(request.user.client_profile, d['image'], d.get('photo_type', 'front'), d['captured_on'], d.get('note', ''))
        audit(request.user, 'progress_photo.upload', p, request)
        client = request.user.client_profile
        if client.share_photos and client.assigned_trainer_id:   # only the fact of a new photo is sent, never the picture itself
            notify(client.assigned_trainer.user, f'New progress photo from {request.user.full_name}', f'{p.get_photo_type_display()} photo taken {p.captured_on:%d %b %Y}. Open their client page to view it.', 'workout', f'/trainer/clients/{client.pk}')
        return Response(self.get_serializer(p).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        self._owner_only()
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._owner_only()
        p = self.get_object()
        p.image.delete(save=False)                         # remove the file as well as the row
        audit(request.user, 'progress_photo.delete', p, request)
        p.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'])
    def image(self, request, pk=None):
        p = self.get_object()
        if request.user.role == Role.TRAINER:               # a trainer's views of a member's photo are logged
            audit(request.user, 'progress_photo.view', p, request)
        try:
            handle = p.image.open('rb')
        except (FileNotFoundError, ValueError, OSError):
            raise NotFound('This photo file is no longer available.')
        r = FileResponse(handle, content_type='image/jpeg')
        r['Cache-Control'] = 'private, no-store'
        r['X-Content-Type-Options'] = 'nosniff'
        return r

    @action(detail=False, methods=['get'])
    def timeline(self, request):
        c = self._target()
        with_meas = request.user.role == Role.CLIENT or c.share_measurements
        months = services.photo_timeline(c, with_meas)
        return Response({'client': c.pk, 'measurements_shown': with_meas, 'months': [
            {'month': m, 'photos': [dict(self.get_serializer(p).data, context=ctx) for p, ctx in rows]} for m, rows in months.items()]})


# ---------------------------------------------------------------- nutrition

class NutritionPlanViewSet(viewsets.ModelViewSet):
    permission_classes = [IsClientOrTrainer]       # admins never see a member's nutrition plan
    serializer_class = NutritionPlanSerializer
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return NutritionPlan.objects.none()
        u = self.request.user
        qs = NutritionPlan.objects.select_related('client__user', 'author').prefetch_related('items', 'supplements')
        if u.role == Role.CLIENT:
            qs = qs.filter(client__user=u)
        elif u.role == Role.TRAINER:
            qs = qs.filter(client__assigned_trainer__user=u)
        if self.request.query_params.get('client'):
            qs = qs.filter(client_id=client_param(self.request))
        return qs

    def _trainer_only(self):
        if self.request.user.role != Role.TRAINER:
            raise PermissionDenied('Only the assigned trainer writes nutrition plans.')

    def perform_create(self, s):
        self._trainer_only()
        client = assigned_client(self.request.user, s.validated_data['client'].pk)
        plan = s.save(author=self.request.user, client=client)
        notify(client.user, 'New nutrition plan', f'{self.request.user.full_name} shared "{plan.title}". It is guidance, not a medical diet.', 'wellness', '/client/nutrition')
        audit(self.request.user, 'nutrition_plan.create', plan, self.request)

    def perform_update(self, s):
        self._trainer_only()
        plan = s.save()
        notify(plan.client.user, 'Nutrition plan updated', f'Your trainer updated "{plan.title}".', 'wellness', '/client/nutrition')

    def perform_destroy(self, instance):
        self._trainer_only()
        instance.delete()


class _OwnedLogViewSet(viewsets.ModelViewSet):
    """Members write their own logs. An assigned trainer can read them. Administrators cannot."""
    permission_classes = [IsClientTrainer]
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']
    model = None

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return MealLog.objects.none()
        u = self.request.user
        qs = self.model.objects.all()
        if u.role == Role.CLIENT:
            qs = qs.filter(client__user=u)
        else:
            qs = qs.filter(client__assigned_trainer__user=u)
            if not self.request.query_params.get('client'):
                raise ValidationError({'client': 'Say which client.'})
        if self.request.query_params.get('client') and u.role != Role.CLIENT:
            qs = qs.filter(client_id=client_param(self.request))
        if self.request.query_params.get('date'):
            qs = qs.filter(logged_on=self.request.query_params['date'])
        return qs

    def _member_only(self):
        if self.request.user.role != Role.CLIENT:
            raise PermissionDenied('Only the member records their own meals and water.')

    def update(self, *a, **k):
        self._member_only()
        return super().update(*a, **k)

    def destroy(self, *a, **k):
        self._member_only()
        return super().destroy(*a, **k)


class MealLogViewSet(_OwnedLogViewSet):
    model = MealLog
    serializer_class = MealLogSerializer

    def perform_create(self, s):
        self._member_only()
        c = self.request.user.client_profile
        day = s.validated_data['logged_on']
        s.save(client=c, plan=services.plan_for(c, day))

    def perform_update(self, s):
        # Correcting the numbers by hand makes them the member's own figures, not an estimate.
        calc = {'calories', 'protein_g', 'carbs_g', 'fat_g'} & set(s.validated_data)
        s.save(**({'is_estimate': s.validated_data.get('is_estimate', False)} if calc else {}))


class HydrationLogViewSet(_OwnedLogViewSet):
    http_method_names = ['get', 'post', 'delete', 'head', 'options']   # a water log is added or removed, never edited
    model = HydrationLog
    serializer_class = HydrationLogSerializer

    def create(self, request, *args, **kwargs):
        self._member_only()
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        log = services.add_water(request.user.client_profile, s.validated_data['amount_ml'])
        return Response(self.get_serializer(log).data, status=status.HTTP_201_CREATED)


def _bundle(client):
    plan = services.plan_for(client)
    return {'client': client.pk, 'client_name': client.user.full_name, 'plan': NutritionPlanSerializer(plan).data if plan else None,
            'today': services.day_summary(client), 'week': services.period_summary(client, 7),
            'meals_today': MealLogSerializer(MealLog.objects.filter(client=client, logged_on=today()), many=True).data,
            'disclaimer': 'Calories and nutrients are estimates from what was entered. This is general guidance, not a medical diet or supplement prescription.'}


@extend_schema(responses=OpenApiTypes.OBJECT)
class MyNutritionView(APIView):
    permission_classes = [role_permission(Role.CLIENT)]

    def get(self, request):
        return Response(_bundle(request.user.client_profile))


@extend_schema(responses=OpenApiTypes.OBJECT)
class ClientNutritionView(APIView):
    permission_classes = [role_permission(Role.TRAINER)]

    def get(self, request, pk):
        return Response(_bundle(assigned_client(request.user, pk)))


@extend_schema(responses=OpenApiTypes.OBJECT)
class FoodsView(APIView):
    permission_classes = [IsClientTrainer]

    def get(self, request):
        return Response(services.search_foods(request.query_params.get('q', '')))
