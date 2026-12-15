from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import AttendanceEvent


class AttendanceEventSerializer(serializers.ModelSerializer):
    member_code = serializers.CharField(source='member.member_code', read_only=True)
    member_name = serializers.CharField(source='member.user.full_name', read_only=True)
    gate_name = serializers.CharField(source='gate.name', read_only=True, default=None)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    source_label = serializers.CharField(source='get_source_display', read_only=True)
    minutes = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceEvent
        fields = ['id', 'member', 'member_code', 'member_name', 'gate_name', 'checked_in_at', 'checked_out_at', 'minutes', 'source', 'source_label', 'status', 'status_label', 'note']

    @extend_schema_field(OpenApiTypes.INT)
    def get_minutes(self, obj):
        return obj.minutes


class ScanSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=300)


class ManualCheckInSerializer(serializers.Serializer):
    member_code = serializers.CharField(max_length=20)
    direction = serializers.ChoiceField(choices=['in', 'out'])
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)
