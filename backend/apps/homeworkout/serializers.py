from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import STATUSES, SOURCES, HomeAssignment, HomeExercise, HomeWorkoutSession


class HomeExerciseSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomeExercise
        fields = ['id', 'slug', 'name', 'description', 'difficulty', 'camera_view', 'body_part', 'muscles', 'instructions', 'tips', 'config']


class HomeAssignmentSerializer(serializers.ModelSerializer):
    exercise_name = serializers.CharField(source='exercise.name', read_only=True)
    exercise_slug = serializers.CharField(source='exercise.slug', read_only=True)
    trainer_name = serializers.CharField(source='trainer.user.full_name', read_only=True)
    target_reps = serializers.IntegerField(read_only=True)

    class Meta:
        model = HomeAssignment
        fields = ['id', 'exercise', 'exercise_name', 'exercise_slug', 'trainer_name', 'sets', 'reps_per_set', 'target_reps', 'note', 'due_on', 'is_active', 'completed_at', 'created_at']


class AssignInputSerializer(serializers.Serializer):
    client = serializers.IntegerField()
    exercise = serializers.IntegerField()
    sets = serializers.IntegerField(min_value=1, max_value=10, default=3)
    reps_per_set = serializers.IntegerField(min_value=1, max_value=50, default=10)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default='')
    due_on = serializers.DateField(required=False, allow_null=True)


class HomeAnalysisSerializer(serializers.Serializer):
    clean_reps = serializers.IntegerField()
    avg_min_angle = serializers.FloatField(allow_null=True)
    best_min_angle = serializers.FloatField(allow_null=True)
    avg_rep_seconds = serializers.FloatField(allow_null=True)
    issue_counts = serializers.DictField(child=serializers.IntegerField())
    feedback = serializers.ListField(child=serializers.CharField())
    improve = serializers.SerializerMethodField()

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_improve(self, obj):
        """What to work on next time, from the flagged conditions of this session (fixed sentences, nothing generated)."""
        from .engine import improve
        return improve(obj.session.exercise.config, obj.issue_counts or {})


class HomeRepSerializer(serializers.Serializer):
    index = serializers.IntegerField(read_only=True)
    min_angle = serializers.FloatField(min_value=0, max_value=180)
    duration_ms = serializers.IntegerField(min_value=1, max_value=120000)
    issues = serializers.ListField(child=serializers.CharField(max_length=30), required=False, max_length=8)


class HomeSessionSerializer(serializers.ModelSerializer):
    exercise_name = serializers.CharField(source='exercise.name', read_only=True)
    exercise_slug = serializers.CharField(source='exercise.slug', read_only=True)
    analysis = HomeAnalysisSerializer(read_only=True)

    class Meta:
        model = HomeWorkoutSession
        fields = ['id', 'exercise', 'exercise_name', 'exercise_slug', 'source', 'started_at', 'duration_seconds', 'reps', 'target_reps', 'status', 'notes', 'analysis']


class HomeSessionDetailSerializer(HomeSessionSerializer):
    records = HomeRepSerializer(source='rep_records', many=True, read_only=True)

    class Meta(HomeSessionSerializer.Meta):
        fields = HomeSessionSerializer.Meta.fields + ['records']


class SaveSessionSerializer(serializers.Serializer):
    exercise = serializers.IntegerField()
    assignment = serializers.IntegerField(required=False, allow_null=True)
    source = serializers.ChoiceField(choices=SOURCES, default='camera')
    started_at = serializers.DateTimeField()
    duration_seconds = serializers.IntegerField(min_value=0, max_value=3 * 3600)
    target_reps = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=500)
    status = serializers.ChoiceField(choices=STATUSES, default='completed')
    notes = serializers.CharField(max_length=300, required=False, allow_blank=True, default='')
    records = HomeRepSerializer(many=True, max_length=300)


class SettingsInputSerializer(serializers.Serializer):
    share_with_trainer = serializers.BooleanField()
