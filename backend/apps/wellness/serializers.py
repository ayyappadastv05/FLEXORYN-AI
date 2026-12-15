from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.utils import today
from apps.core.validators import validate_image_upload

from .models import HydrationLog, MealLog, MealScheduleItem, NutritionPlan, ProgressPhoto, SupplementReminder


class ProgressPhotoSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(write_only=True, validators=[validate_image_upload])
    image_path = serializers.SerializerMethodField()
    type_label = serializers.CharField(source='get_photo_type_display', read_only=True)

    class Meta:
        model = ProgressPhoto
        fields = ['id', 'image', 'image_path', 'photo_type', 'type_label', 'captured_on', 'note', 'created_at']
        read_only_fields = ['id', 'created_at']

    @extend_schema_field(OpenApiTypes.STR)
    def get_image_path(self, obj):
        return f'/api/progress-photos/{obj.pk}/image/'    # an API route that checks access on every request, never a file URL

    def validate_captured_on(self, v):
        if v > today():
            raise serializers.ValidationError('The photo date cannot be in the future.')
        return v

    def update(self, instance, validated):
        validated.pop('image', None)                       # a photo is replaced by deleting it and uploading again
        return super().update(instance, validated)


class MealScheduleItemSerializer(serializers.ModelSerializer):
    slot_label = serializers.CharField(source='get_slot_display', read_only=True)

    class Meta:
        model = MealScheduleItem
        fields = ['id', 'slot', 'slot_label', 'time', 'description', 'est_calories', 'protein_g', 'carbs_g', 'fat_g', 'notes']


class SupplementReminderSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplementReminder
        fields = ['id', 'name', 'instruction', 'time']


class NutritionPlanSerializer(serializers.ModelSerializer):
    items = MealScheduleItemSerializer(many=True, required=False)
    supplements = SupplementReminderSerializer(many=True, required=False)
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    author_name = serializers.CharField(source='author.full_name', read_only=True, default=None)

    class Meta:
        model = NutritionPlan
        fields = ['id', 'client', 'client_name', 'author_name', 'title', 'start_date', 'end_date', 'calorie_target', 'water_goal_ml', 'notes', 'is_active', 'items', 'supplements', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate(self, a):
        start = a.get('start_date', getattr(self.instance, 'start_date', None))
        end = a.get('end_date', getattr(self.instance, 'end_date', None))
        if start and end and end < start:
            raise serializers.ValidationError({'end_date': 'The end date must be on or after the start date.'})
        return a

    def _write_children(self, plan, items, supps):
        if items is not None:
            plan.items.all().delete()
            MealScheduleItem.objects.bulk_create([MealScheduleItem(plan=plan, **i) for i in items])
        if supps is not None:
            plan.supplements.all().delete()
            SupplementReminder.objects.bulk_create([SupplementReminder(plan=plan, **s) for s in supps])

    def create(self, validated):
        items, supps = validated.pop('items', []), validated.pop('supplements', [])
        plan = NutritionPlan.objects.create(**validated)
        self._write_children(plan, items, supps)
        return plan

    def update(self, instance, validated):
        items, supps = validated.pop('items', None), validated.pop('supplements', None)
        validated.pop('client', None)                      # a plan never moves to another member
        for k, v in validated.items():
            setattr(instance, k, v)
        instance.save()
        self._write_children(instance, items, supps)
        return instance


class MealLogSerializer(serializers.ModelSerializer):
    slot_label = serializers.CharField(source='get_slot_display', read_only=True)

    class Meta:
        model = MealLog
        fields = ['id', 'logged_on', 'slot', 'slot_label', 'description', 'calories', 'protein_g', 'carbs_g', 'fat_g', 'is_estimate', 'note']
        read_only_fields = ['id']

    def validate_logged_on(self, v):
        if v > today():
            raise serializers.ValidationError('You cannot log a meal for a future date.')
        return v


class HydrationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = HydrationLog
        fields = ['id', 'logged_on', 'logged_at', 'amount_ml']
        read_only_fields = ['id', 'logged_on', 'logged_at']
