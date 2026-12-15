from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from apps.accounts.models import ClientProfile, TrainerAvailability, TrainerSession, ClientFeedback
from apps.core.utils import today
from apps.equipment.models import Equipment

from . import plans as plan_service
from .models import (AdaptationItem, AdaptationProposal, BodyMeasurement, Exercise, ExerciseAlternative, RecoveryRecord, WorkoutExercise, WorkoutPlan,
                     WorkoutPlanRevision, WorkoutProgress, RESTRICTION_TAGS)


class ExerciseSerializer(serializers.ModelSerializer):
    available = serializers.SerializerMethodField()
    muscle_group_label = serializers.CharField(source='get_muscle_group_display', read_only=True)
    equipment_label = serializers.CharField(source='get_equipment_type_display', read_only=True)

    class Meta:
        model = Exercise
        fields = ['id', 'name', 'description', 'instructions', 'muscle_group', 'muscle_group_label', 'secondary_muscles', 'equipment_type', 'equipment_label',
                  'difficulty', 'goal_tags', 'stress_tags', 'video_url', 'is_active', 'available']

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_available(self, obj):
        usable = self.context.get('usable_types')
        return plan_service.exercise_available(obj, usable)

    def validate_stress_tags(self, v):
        bad = [t for t in v if t not in RESTRICTION_TAGS]
        if bad:
            raise serializers.ValidationError(f'Unknown joint tags: {", ".join(bad)}. Use: {", ".join(RESTRICTION_TAGS)}.')
        return v

    def validate_video_url(self, v):
        if v and not v.startswith(('https://', 'http://')):
            raise serializers.ValidationError('Enter a full link starting with https://.')
        return v


class AlternativeSerializer(serializers.ModelSerializer):
    exercise_name = serializers.CharField(source='exercise.name', read_only=True)
    alternative_name = serializers.CharField(source='alternative.name', read_only=True)

    class Meta:
        model = ExerciseAlternative
        fields = ['id', 'exercise', 'exercise_name', 'alternative', 'alternative_name', 'rationale', 'priority']

    def validate(self, a):
        if a.get('exercise') and a['exercise'] == a.get('alternative'):
            raise serializers.ValidationError('An exercise cannot be its own alternative.')
        return a


class PlanItemSerializer(serializers.ModelSerializer):
    exercise_name = serializers.CharField(source='exercise.name', read_only=True)
    muscle_group = serializers.CharField(source='exercise.muscle_group', read_only=True)
    equipment_type = serializers.CharField(source='exercise.equipment_type', read_only=True)
    instructions = serializers.CharField(source='exercise.instructions', read_only=True)
    video_url = serializers.CharField(source='exercise.video_url', read_only=True)
    original_exercise_name = serializers.CharField(source='original_exercise.name', read_only=True, default=None)
    available = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutExercise
        fields = ['id', 'exercise', 'exercise_name', 'muscle_group', 'equipment_type', 'instructions', 'video_url', 'day', 'order', 'sets', 'reps', 'weight_kg',
                  'rest_seconds', 'notes', 'original_exercise_name', 'available']

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_available(self, obj):
        return plan_service.exercise_available(obj.exercise, self.context.get('usable_types'))

    def validate_reps(self, v):
        import re
        if not re.fullmatch(r'\d{1,3}(-\d{1,3})?( ?(s|sec|min))?', v.strip()):
            raise serializers.ValidationError('Use a number, a range like 8-12, or a time like 30s or 20 min.')
        return v.strip()


class PlanSerializer(serializers.ModelSerializer):
    items = PlanItemSerializer(many=True, read_only=True)
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    trainer_name = serializers.CharField(source='trainer.user.full_name', read_only=True, default=None)
    pending_adaptations = serializers.SerializerMethodField()
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutPlan
        fields = ['id', 'client', 'client_name', 'trainer', 'trainer_name', 'title', 'goal', 'level', 'status', 'version', 'start_date', 'end_date', 'notes',
                  'ai_generated', 'items', 'pending_adaptations', 'disclaimer', 'created_at', 'updated_at']
        read_only_fields = ['trainer', 'status', 'version', 'ai_generated']

    @extend_schema_field(OpenApiTypes.INT)
    def get_pending_adaptations(self, obj):
        return obj.adaptation_proposals.filter(status='pending').count()

    @extend_schema_field(OpenApiTypes.STR)
    def get_disclaimer(self, obj):
        return 'Drafted from the exercise library by rules. A trainer must review it before it is activated.' if obj.ai_generated and obj.status == 'draft' else ''


class PlanListSerializer(PlanSerializer):
    item_count = serializers.IntegerField(read_only=True, default=0)

    class Meta(PlanSerializer.Meta):
        fields = [f for f in PlanSerializer.Meta.fields if f != 'items'] + ['item_count']


class PlanCreateSerializer(serializers.Serializer):
    client = serializers.PrimaryKeyRelatedField(queryset=ClientProfile.objects.select_related('user', 'assigned_trainer__user'))
    title = serializers.CharField(max_length=140)
    goal = serializers.CharField(required=False)
    level = serializers.CharField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    items = serializers.ListField(child=serializers.DictField(), required=False)

    def validate(self, a):
        if a.get('start_date') and a.get('end_date') and a['end_date'] < a['start_date']:
            raise serializers.ValidationError('The plan cannot end before it starts.')
        clean = []
        for row in a.get('items', []):
            s = PlanItemSerializer(data=row)
            s.is_valid(raise_exception=True)
            clean.append(s.validated_data)
        a['items'] = clean
        return a


class DraftSerializer(serializers.Serializer):
    client = serializers.PrimaryKeyRelatedField(queryset=ClientProfile.objects.select_related('user', 'assigned_trainer__user'))
    days_per_week = serializers.IntegerField(min_value=1, max_value=6, default=3)


class RevisionSerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source='changed_by.full_name', read_only=True, default='System')

    class Meta:
        model = WorkoutPlanRevision
        fields = ['id', 'version', 'reason', 'changed_by_name', 'created_at', 'snapshot']


class ProgressSerializer(serializers.ModelSerializer):
    exercise_name = serializers.CharField(source='exercise.name', read_only=True)
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    exercise = serializers.PrimaryKeyRelatedField(queryset=Exercise.objects.all(), required=False)
    plan_item = serializers.PrimaryKeyRelatedField(queryset=WorkoutExercise.objects.all(), required=False, allow_null=True)
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all(), required=False, allow_null=True)

    class Meta:
        model = WorkoutProgress
        fields = ['id', 'client_name', 'plan_item', 'exercise', 'exercise_name', 'equipment', 'logged_on', 'sets_done', 'reps_done', 'weight_kg', 'duration_minutes',
                  'completed', 'effort', 'notes']

    def validate_logged_on(self, v):
        if v > today():
            raise serializers.ValidationError('You cannot log a workout in the future.')
        if v < today() - timedelta(days=60):
            raise serializers.ValidationError('You can log workouts from the last 60 days.')
        return v

    def validate(self, a):
        client = self.context['client']
        item = a.get('plan_item')
        if item is not None and item.plan.client_id != client.pk:
            raise serializers.ValidationError('That exercise is not in one of your plans.')
        if 'exercise' not in a:
            if item is None:
                raise serializers.ValidationError('Choose the exercise you did.')
            a['exercise'] = item.exercise
        return a


class RecoverySerializer(serializers.ModelSerializer):
    guidance = serializers.SerializerMethodField()

    class Meta:
        model = RecoveryRecord
        fields = ['id', 'recorded_on', 'sleep_hours', 'soreness', 'fatigue', 'hydration_glasses', 'notes', 'guidance']

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_guidance(self, obj):
        from .recovery import guidance_for
        prev = RecoveryRecord.objects.filter(client=obj.client, recorded_on__lt=obj.recorded_on).order_by('-recorded_on')[:2]
        return guidance_for(obj, prev)

    def validate_recorded_on(self, v):
        if v > today():
            raise serializers.ValidationError('You cannot record a future day.')
        return v


class MeasurementSerializer(serializers.ModelSerializer):
    class Meta:
        model = BodyMeasurement
        fields = ['id', 'measured_on', 'weight_kg', 'waist_cm', 'chest_cm', 'hip_cm', 'body_fat_pct']

    def validate(self, a):
        if not any(a.get(k) is not None for k in ('weight_kg', 'waist_cm', 'chest_cm', 'hip_cm', 'body_fat_pct')):
            raise serializers.ValidationError('Enter at least one measurement.')
        if a.get('measured_on') and a['measured_on'] > today():
            raise serializers.ValidationError('You cannot record a future date.')
        return a


class AdaptationItemSerializer(serializers.ModelSerializer):
    original_name = serializers.CharField(source='original_exercise.name', read_only=True, default=None)
    suggested_name = serializers.CharField(source='suggested_exercise.name', read_only=True, default=None)
    final_name = serializers.CharField(source='final_exercise.name', read_only=True, default=None)

    class Meta:
        model = AdaptationItem
        fields = ['id', 'day', 'original_exercise', 'original_name', 'candidates', 'suggested_exercise', 'suggested_name', 'final_action', 'final_exercise', 'final_name']


class AdaptationSerializer(serializers.ModelSerializer):
    items = AdaptationItemSerializer(many=True, read_only=True)
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)
    equipment_status = serializers.CharField(source='equipment.status', read_only=True)
    client_name = serializers.CharField(source='plan.client.user.full_name', read_only=True)
    plan_title = serializers.CharField(source='plan.title', read_only=True)
    decided_by_name = serializers.CharField(source='decided_by.full_name', read_only=True, default=None)
    note = serializers.SerializerMethodField()

    class Meta:
        model = AdaptationProposal
        fields = ['id', 'equipment', 'equipment_name', 'equipment_code', 'equipment_status', 'plan', 'plan_title', 'client_name', 'status', 'reason', 'items',
                  'decided_by_name', 'decided_at', 'decision_note', 'resulting_version', 'created_at', 'note']

    @extend_schema_field(OpenApiTypes.STR)
    def get_note(self, obj):
        return 'Suggestions come from curated relations and simple rules (muscle group, goal, level, restrictions, equipment). Nothing changes until you decide.'


class ItemDecisionSerializer(serializers.Serializer):
    item = serializers.IntegerField()
    action = serializers.ChoiceField(choices=['substitute', 'keep', 'remove'])
    exercise = serializers.IntegerField(required=False)


class AdaptationDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=['approve', 'modify', 'reject'])
    items = ItemDecisionSerializer(many=True, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class AvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainerAvailability
        fields = ['id', 'trainer', 'weekday', 'start_time', 'end_time']
        read_only_fields = ['trainer']

    def validate(self, a):
        inst = self.instance
        start = a.get('start_time', getattr(inst, 'start_time', None))
        end = a.get('end_time', getattr(inst, 'end_time', None))
        if start is None or end is None:
            raise serializers.ValidationError('Both a start time and an end time are required.')
        if end <= start:
            raise serializers.ValidationError('The end time must be after the start time.')
        return a


class SessionSerializer(serializers.ModelSerializer):
    trainer_name = serializers.CharField(source='trainer.user.full_name', read_only=True)
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    client = serializers.PrimaryKeyRelatedField(queryset=ClientProfile.objects.all(), required=False)

    class Meta:
        model = TrainerSession
        fields = ['id', 'trainer', 'trainer_name', 'client', 'client_name', 'title', 'starts_at', 'ends_at', 'status', 'notes']
        read_only_fields = ['trainer', 'status']

    def validate(self, a):
        if a['ends_at'] <= a['starts_at']:
            raise serializers.ValidationError('The session must end after it starts.')
        if (a['ends_at'] - a['starts_at']) > timedelta(hours=4):
            raise serializers.ValidationError('Sessions can be at most 4 hours long.')
        if a['starts_at'] < timezone.now():
            raise serializers.ValidationError('Choose a time in the future.')
        return a


class FeedbackSerializer(serializers.ModelSerializer):
    client_name = serializers.SerializerMethodField()
    trainer_name = serializers.CharField(source='trainer.user.full_name', read_only=True)

    class Meta:
        model = ClientFeedback
        fields = ['id', 'trainer', 'trainer_name', 'client_name', 'rating', 'comment', 'created_at']
        read_only_fields = ['trainer']

    @extend_schema_field(OpenApiTypes.STR)
    def get_client_name(self, obj):
        return obj.client.user.full_name
