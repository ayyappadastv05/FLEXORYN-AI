from rest_framework import serializers

from .models import AuditLog
from .services import DEFAULT_SETTINGS


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ['id', 'actor_label', 'action', 'target_type', 'target_id', 'detail', 'ip_address', 'created_at']


class SettingUpdateSerializer(serializers.Serializer):
    value = serializers.JSONField()

    def validate(self, attrs):
        key = self.context['key']
        if key not in DEFAULT_SETTINGS:
            raise serializers.ValidationError('Unknown setting.')
        default = DEFAULT_SETTINGS[key][0]
        value = attrs['value']
        if isinstance(default, bool) and not isinstance(value, bool):
            raise serializers.ValidationError('This setting must be true or false.')
        if isinstance(default, int) and not isinstance(default, bool):
            if not isinstance(value, int) or isinstance(value, bool) or not (0 <= value <= 100000):
                raise serializers.ValidationError('This setting must be a whole number.')
        if isinstance(default, list) and not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
            raise serializers.ValidationError('This setting must be a list of text values.')
        if isinstance(default, str) and (not isinstance(value, str) or not value.strip()):
            raise serializers.ValidationError('This setting must be text.')
        return attrs
