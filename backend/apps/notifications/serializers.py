from rest_framework import serializers

from .models import ALWAYS_ON, Notification, NotificationDelivery


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'title', 'message', 'category', 'link', 'is_read', 'created_at']


class BroadcastSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=160)
    message = serializers.CharField(max_length=2000)
    audience = serializers.ChoiceField(choices=['all', 'client', 'trainer', 'maintenance', 'admin'])


class PreferenceSerializer(serializers.Serializer):
    muted_categories = serializers.ListField(child=serializers.CharField(), required=False)
    quiet_start = serializers.TimeField(required=False, allow_null=True)
    quiet_end = serializers.TimeField(required=False, allow_null=True)
    push_enabled = serializers.BooleanField(required=False)

    def validate_muted_categories(self, v):
        valid = {c for c, _ in Notification.Category.choices}
        bad = [c for c in v if c not in valid]
        if bad:
            raise serializers.ValidationError(f'Unknown categories: {", ".join(bad)}.')
        locked = [c for c in v if c in ALWAYS_ON]
        if locked:
            raise serializers.ValidationError(f'These cannot be switched off: {", ".join(locked)}.')
        return sorted(set(v))

    def validate(self, a):
        s, e = a.get('quiet_start'), a.get('quiet_end')
        if (s is None) != (e is None) and ('quiet_start' in a and 'quiet_end' in a):
            raise serializers.ValidationError('Set both a start and an end for quiet hours, or neither.')
        if s is not None and e is not None and s == e:
            raise serializers.ValidationError('Quiet hours cannot start and end at the same time.')
        return a


class DeliverySerializer(serializers.ModelSerializer):
    outcome_label = serializers.CharField(source='get_outcome_display', read_only=True)

    class Meta:
        model = NotificationDelivery
        fields = ['id', 'category', 'title', 'channel', 'outcome', 'outcome_label', 'created_at']
