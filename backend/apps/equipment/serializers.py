from rest_framework import serializers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from .constants import STATUS_CHOICES, STATUS_LABELS
from .models import Equipment, EquipmentInspection, EquipmentStatusHistory, EquipmentUsage
from .services import scan_url


class EquipmentPublicSerializer(serializers.ModelSerializer):
    """What clients and trainers may see: identity and availability, nothing about costs, serials or internal notes."""
    status_label = serializers.SerializerMethodField()
    availability = serializers.CharField(read_only=True)
    equipment_type_label = serializers.CharField(source='get_equipment_type_display', read_only=True)

    class Meta:
        model = Equipment
        fields = ['id', 'code', 'name', 'equipment_type', 'equipment_type_label', 'location', 'status', 'status_label', 'availability', 'status_changed_at', 'photo']

    @extend_schema_field(OpenApiTypes.STR)
    def get_status_label(self, obj):
        return STATUS_LABELS[obj.status]


class EquipmentSerializer(EquipmentPublicSerializer):
    qr_url = serializers.SerializerMethodField()
    backup_code_display = serializers.SerializerMethodField()
    open_tasks = serializers.IntegerField(read_only=True, default=0)
    last_inspection_at = serializers.DateTimeField(read_only=True, default=None)
    risk_score = serializers.IntegerField(read_only=True, default=None)
    risk_level = serializers.CharField(read_only=True, default=None)

    class Meta:
        model = Equipment
        fields = EquipmentPublicSerializer.Meta.fields + ['brand', 'model_number', 'serial_number', 'installed_on', 'warranty_until', 'purchase_cost', 'notes',
                                                           'qr_url', 'backup_code', 'backup_code_display', 'open_tasks', 'last_inspection_at', 'risk_score', 'risk_level', 'created_at']
        read_only_fields = ['status', 'status_changed_at', 'backup_code']

    @extend_schema_field(OpenApiTypes.STR)
    def get_qr_url(self, obj):
        return scan_url(obj)

    @extend_schema_field(OpenApiTypes.STR)
    def get_backup_code_display(self, obj):
        from .services import format_backup_code
        return format_backup_code(obj.backup_code)

    def validate_code(self, value):
        value = value.strip().upper()
        clash = Equipment.objects.filter(code=value)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError('Another machine already has this code.')
        return value


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=STATUS_CHOICES)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


class StatusHistorySerializer(serializers.ModelSerializer):
    old_label = serializers.SerializerMethodField()
    new_label = serializers.SerializerMethodField()
    changed_by_name = serializers.CharField(source='changed_by.full_name', default='System', read_only=True)

    class Meta:
        model = EquipmentStatusHistory
        fields = ['id', 'old_status', 'old_label', 'new_status', 'new_label', 'reason', 'source', 'changed_by_name', 'changed_at']

    def get_old_label(self, o):
        return STATUS_LABELS[o.old_status]

    def get_new_label(self, o):
        return STATUS_LABELS[o.new_status]


class UsageSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.full_name', default=None, read_only=True)

    class Meta:
        model = EquipmentUsage
        fields = ['id', 'equipment', 'user_name', 'used_on', 'sessions', 'minutes', 'source']
        read_only_fields = ['equipment', 'source']

    def validate_minutes(self, v):
        if not 1 <= v <= 600:
            raise serializers.ValidationError('Minutes must be between 1 and 600.')
        return v


class InspectionSerializer(serializers.ModelSerializer):
    inspector_name = serializers.CharField(source='inspector.full_name', default=None, read_only=True)
    set_status = serializers.ChoiceField(choices=STATUS_CHOICES, write_only=True, required=False)

    class Meta:
        model = EquipmentInspection
        fields = ['id', 'equipment', 'inspector_name', 'inspected_at', 'result', 'checklist', 'notes', 'set_status']
        read_only_fields = ['equipment', 'inspected_at']

    def validate_checklist(self, value):
        if not isinstance(value, list) or len(value) > 30:
            raise serializers.ValidationError('The checklist must be a list of up to 30 items.')
        for row in value:
            if not isinstance(row, dict) or 'item' not in row or not isinstance(row.get('ok'), bool):
                raise serializers.ValidationError('Each checklist entry needs an item name and ok true or false.')
        return [{'item': str(r['item'])[:80], 'ok': r['ok']} for r in value]


class ScanUsageSerializer(serializers.Serializer):
    minutes = serializers.IntegerField(min_value=1, max_value=600)
