from rest_framework import serializers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from apps.accounts.models import MaintenanceStaff
from apps.equipment.constants import COMPLAINT_CATEGORIES, FAULT_CATEGORIES, PRIORITIES, SEVERITIES
from apps.equipment.models import Equipment

from .models import (Complaint, FaultReport, MaintenanceHistory, MaintenanceRiskAssessment, MaintenanceTask, PreventiveSchedule, SparePart,
                     SparePartUsage)


class ComplaintCreateSerializer(serializers.Serializer):
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all(), required=False)
    qr_token = serializers.CharField(required=False, max_length=64)
    machine_code = serializers.CharField(required=False, max_length=12, help_text='The 5-digit number printed under the QR code, for when the QR cannot be scanned.')
    description = serializers.CharField(min_length=10, max_length=2000)
    safety_concern = serializers.BooleanField(required=False, default=False)
    photo = serializers.ImageField(required=False)
    video = serializers.FileField(required=False)
    category = serializers.ChoiceField(choices=COMPLAINT_CATEGORIES, required=False, default='other')
    urgency_note = serializers.CharField(required=False, allow_blank=True, max_length=200)

    def validate(self, attrs):
        if 'equipment' not in attrs:
            token = attrs.get('qr_token')
            eq = Equipment.objects.filter(qr_token=token).first() if token else None
            if eq is None and attrs.get('machine_code'):
                from apps.equipment.services import find_by_backup_code
                eq = find_by_backup_code(attrs['machine_code'])
                if eq is None:
                    raise serializers.ValidationError({'machine_code': 'No machine has this number. Check the 5 digits under the QR code.'})
            if eq is None:
                raise serializers.ValidationError('Choose a machine, scan its QR code or type the 5-digit number under it.')
            attrs['equipment'] = eq
        if attrs.get('photo') is not None:
            from apps.core.validators import validate_image_upload
            validate_image_upload(attrs['photo'])
        if attrs.get('video') is not None:
            from apps.core.validators import validate_video_upload
            validate_video_upload(attrs['video'])
        return attrs


class ComplaintSerializer(serializers.ModelSerializer):
    """What the reporter (and staff) see. The AI's internals are staff-only and live on the fault report."""
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)
    reporter_name = serializers.CharField(source='reporter.full_name', read_only=True, default=None)
    fault_id = serializers.IntegerField(source='fault_report.id', read_only=True, default=None)
    progress = serializers.SerializerMethodField()
    complaint_id = serializers.CharField(read_only=True)
    category_label = serializers.CharField(source='get_category_display', read_only=True)
    equipment_status = serializers.CharField(source='equipment.status', read_only=True)
    equipment_status_label = serializers.CharField(source='equipment.get_status_display', read_only=True)
    eta_at = serializers.DateTimeField(source='fault_report.eta_at', read_only=True, default=None)
    accepted_by_name = serializers.CharField(source='accepted_by.full_name', read_only=True, default=None)
    has_photo = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = ['id', 'complaint_id', 'equipment', 'equipment_name', 'equipment_code', 'equipment_status', 'equipment_status_label', 'reporter_name', 'reporter_role',
                  'category', 'category_label', 'urgency_note', 'description', 'safety_concern', 'has_photo', 'has_video', 'status', 'resolution_note', 'created_at',
                  'fault_id', 'progress', 'accepted_by_name', 'accepted_at', 'eta_at', 'timeline']

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_has_photo(self, obj):
        return bool(obj.photo)

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_has_video(self, obj):
        return bool(obj.video)

    @extend_schema_field({"type": "array", "items": {"type": "object"}})
    def get_timeline(self, obj):
        """The reporter's view of the QR workflow: each step is done, current or still to come. No staff-only detail."""
        f = getattr(obj, 'fault_report', None)
        tasks = list(f.tasks.all()) if f else []
        status = {t.status for t in tasks}
        closed = obj.status in ('resolved', 'dismissed')
        steps = [('reported', 'Reported', True), ('accepted', 'Accepted by maintenance', bool(obj.accepted_at) or closed or bool(f and f.confirmation_status != 'pending')),
                 ('inspected', 'Inspected', bool(f and (f.confirmation_status in ('confirmed', 'modified') or f.inspections.exists())) or closed),
                 ('repair', 'Repair in progress', bool(status & {'in_progress', 'awaiting_parts', 'awaiting_approval', 'awaiting_verification', 'completed'}) or obj.status == 'resolved'),
                 ('verified', 'Verified safe', obj.status == 'resolved'), ('closed', 'Closed', closed)]
        if obj.status == 'dismissed':
            steps = [s for s in steps if s[0] in ('reported', 'accepted', 'inspected', 'closed')]
        out, current_set = [], False
        for key, label, done in steps:
            state = 'done' if done else ('current' if not current_set else 'todo')
            current_set = current_set or not done
            out.append({'key': key, 'label': label, 'state': state})
        return out

    @extend_schema_field(OpenApiTypes.STR)
    def get_progress(self, obj):
        f = getattr(obj, 'fault_report', None)
        if obj.status == 'resolved':
            return 'Fixed'
        if obj.status == 'dismissed':
            return 'No fault found'
        if f is None or f.confirmation_status == 'pending':
            return 'Waiting for maintenance to look at it'
        return 'Maintenance is working on it'


class FaultReportSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)
    ai_category_label = serializers.CharField(source='get_ai_category_display', read_only=True)
    final_category = serializers.CharField(read_only=True)
    final_priority = serializers.CharField(read_only=True)
    reporter_name = serializers.CharField(source='complaint.reporter.full_name', read_only=True, default=None)
    reporter_role = serializers.CharField(source='complaint.reporter_role', read_only=True, default=None)
    safety_concern = serializers.BooleanField(source='complaint.safety_concern', read_only=True, default=False)
    complaint_id = serializers.CharField(source='complaint.complaint_id', read_only=True, default=None)
    complaint = serializers.PrimaryKeyRelatedField(read_only=True)
    reporter_category = serializers.CharField(source='complaint.get_category_display', read_only=True, default=None)
    urgency_note = serializers.CharField(source='complaint.urgency_note', read_only=True, default='')
    has_photo = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    accepted_by_name = serializers.CharField(source='complaint.accepted_by.full_name', read_only=True, default=None)
    accepted_at = serializers.DateTimeField(source='complaint.accepted_at', read_only=True, default=None)
    complaint_status = serializers.CharField(source='complaint.status', read_only=True, default=None)
    equipment_status = serializers.CharField(source='equipment.status', read_only=True)
    inspections = serializers.SerializerMethodField()
    confirmed_by_name = serializers.CharField(source='confirmed_by.full_name', read_only=True, default=None)
    task_ids = serializers.SerializerMethodField()
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = FaultReport
        fields = ['id', 'equipment', 'equipment_name', 'equipment_code', 'source', 'description', 'complaint', 'complaint_id', 'complaint_status', 'reporter_category', 'urgency_note', 'accepted_by_name', 'accepted_at', 'equipment_status', 'eta_at',
                  'inspections', 'reporter_name', 'reporter_role', 'safety_concern', 'has_photo', 'has_video',
                  'ai_category', 'ai_category_label', 'ai_priority', 'ai_confidence', 'ai_reasoning', 'ai_possible_causes', 'ai_safety_note', 'ai_source',
                  'image_quality', 'confirmation_status', 'confirmed_category', 'confirmed_priority', 'confirmed_by_name', 'confirmed_at', 'staff_notes',
                  'final_category', 'final_priority', 'task_ids', 'created_at', 'disclaimer']

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_has_photo(self, obj):
        return bool(obj.complaint and obj.complaint.photo)

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_has_video(self, obj):
        return bool(obj.complaint and obj.complaint.video)

    @extend_schema_field({"type": "array", "items": {"type": "object"}})
    def get_inspections(self, obj):
        return [{'id': i.id, 'inspector': i.inspector.full_name if i.inspector else None, 'at': i.inspected_at, 'findings': i.notes, 'damage_type': i.damage_type,
                 'severity': i.severity, 'safe_to_use': i.safe_to_use, 'has_photo': bool(i.photo)} for i in obj.inspections.select_related('inspector')]

    @extend_schema_field({"type": "array", "items": {"type": "integer"}})
    def get_task_ids(self, obj):
        return list(obj.tasks.values_list('id', flat=True))

    @extend_schema_field(OpenApiTypes.STR)
    def get_disclaimer(self, obj):
        return ('Suggested by Gemini from the reporter\'s words. Not a diagnosis. Staff must inspect and confirm.' if obj.ai_source == 'gemini'
                else 'Suggested by keyword rules because the AI service was not used. Not a diagnosis. Staff must inspect and confirm.')


class ReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=['confirm', 'modify', 'reject'])
    category = serializers.ChoiceField(choices=FAULT_CATEGORIES, required=False)
    priority = serializers.ChoiceField(choices=PRIORITIES, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class InspectFaultSerializer(serializers.Serializer):
    findings = serializers.CharField(max_length=2000)
    damage_type = serializers.CharField(required=False, allow_blank=True, max_length=80)
    severity = serializers.ChoiceField(choices=SEVERITIES, default='moderate')
    safe_to_use = serializers.BooleanField()
    priority = serializers.ChoiceField(choices=PRIORITIES, required=False)
    eta_at = serializers.DateTimeField(required=False, allow_null=True)
    photo = serializers.ImageField(required=False)

    def validate_photo(self, value):
        from apps.core.validators import validate_image_upload
        validate_image_upload(value)
        return value


class EtaSerializer(serializers.Serializer):
    eta_at = serializers.DateTimeField()


class VerifySerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=['passed', 'failed'])
    safety_confirmed = serializers.BooleanField(required=False, default=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class MaintenanceTaskSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)
    equipment_status = serializers.CharField(source='equipment.status', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.user.full_name', read_only=True, default=None)
    assigned_to = serializers.PrimaryKeyRelatedField(queryset=MaintenanceStaff.objects.all(), required=False, allow_null=True)
    fault_category = serializers.CharField(source='fault_report.final_category', read_only=True, default=None)
    parts = serializers.SerializerMethodField()
    needs_approval_over = serializers.SerializerMethodField()
    completed_by_name = serializers.CharField(source='completed_by.full_name', read_only=True, default=None)
    verifications = serializers.SerializerMethodField()
    can_verify = serializers.SerializerMethodField()
    has_evidence = serializers.SerializerMethodField()
    complaint_id = serializers.CharField(source='fault_report.complaint.complaint_id', read_only=True, default=None)

    class Meta:
        model = MaintenanceTask
        fields = ['id', 'equipment', 'equipment_name', 'equipment_code', 'equipment_status', 'fault_report', 'fault_category', 'title', 'description', 'task_type',
                  'priority', 'status', 'assigned_to', 'assigned_to_name', 'due_date', 'started_at', 'completed_at', 'estimated_cost', 'actual_cost',
                  'resolution_notes', 'approval_status', 'approval_note', 'parts', 'needs_approval_over', 'created_at', 'eta_at', 'completed_by_name', 'verifications',
                  'can_verify', 'has_evidence', 'complaint_id']
        read_only_fields = ['status', 'started_at', 'completed_at', 'actual_cost', 'resolution_notes', 'approval_status', 'approval_note', 'fault_report']

    @extend_schema_field({"type": "array", "items": {"type": "object"}})
    def get_verifications(self, obj):
        return [{'id': v.id, 'outcome': v.outcome, 'verifier': v.verifier.full_name if v.verifier else None, 'at': v.verified_at, 'safety_confirmed': v.safety_confirmed,
                 'notes': v.notes} for v in obj.verifications.select_related('verifier')]

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_can_verify(self, obj):
        request = self.context.get('request')
        if obj.status != 'awaiting_verification' or request is None:
            return False
        from .services import can_verify
        return can_verify(request.user, obj)

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_has_evidence(self, obj):
        return bool(obj.completion_evidence)

    @extend_schema_field({"type": "array", "items": {"type": "object"}})
    def get_parts(self, obj):
        return [{'id': u.id, 'name': u.part.name, 'sku': u.part.sku, 'quantity': u.quantity, 'unit_cost': u.unit_cost} for u in obj.parts_used.select_related('part')]

    @extend_schema_field(OpenApiTypes.NUMBER)
    def get_needs_approval_over(self, obj):
        from .services import repair_threshold
        return repair_threshold() if obj.task_type in ('repair', 'replacement') else None


class TaskCreateSerializer(serializers.Serializer):
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all())
    fault_report = serializers.PrimaryKeyRelatedField(queryset=FaultReport.objects.all(), required=False, allow_null=True)
    title = serializers.CharField(max_length=160)
    description = serializers.CharField(required=False, allow_blank=True)
    task_type = serializers.ChoiceField(choices=MaintenanceTask.Type.choices, default='repair')
    priority = serializers.ChoiceField(choices=PRIORITIES, default='medium')
    due_date = serializers.DateField(required=False, allow_null=True)
    estimated_cost = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, min_value=0, default=0)
    assigned_to = serializers.PrimaryKeyRelatedField(queryset=MaintenanceStaff.objects.all(), required=False, allow_null=True)

    def validate(self, attrs):
        fault = attrs.get('fault_report')
        if fault is not None and fault.equipment_id != attrs['equipment'].pk:
            raise serializers.ValidationError('That fault report belongs to a different machine.')
        return attrs


class CompleteSerializer(serializers.Serializer):
    resolution_notes = serializers.CharField(max_length=2000)
    actual_cost = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, min_value=0)
    evidence = serializers.ImageField(required=False)

    def validate_evidence(self, value):
        from apps.core.validators import validate_image_upload
        validate_image_upload(value)
        return value


class AssignSerializer(serializers.Serializer):
    staff = serializers.PrimaryKeyRelatedField(queryset=MaintenanceStaff.objects.all())


class UsePartSerializer(serializers.Serializer):
    part = serializers.PrimaryKeyRelatedField(queryset=SparePart.objects.all())
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class DecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class NoteSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300)


class SparePartSerializer(serializers.ModelSerializer):
    is_low = serializers.BooleanField(read_only=True)

    class Meta:
        model = SparePart
        fields = ['id', 'sku', 'name', 'compatible_types', 'quantity', 'reorder_level', 'unit_cost', 'supplier', 'is_low']


class PreventiveScheduleSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)

    class Meta:
        model = PreventiveSchedule
        fields = ['id', 'equipment', 'equipment_name', 'equipment_code', 'title', 'interval_days', 'last_done', 'next_due', 'assigned_to', 'is_active']
        read_only_fields = ['last_done']


class HistorySerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)
    performed_by_name = serializers.CharField(source='performed_by.full_name', read_only=True, default='System')

    class Meta:
        model = MaintenanceHistory
        fields = ['id', 'equipment', 'equipment_name', 'equipment_code', 'task', 'kind', 'summary', 'performed_by_name', 'cost', 'occurred_at']


class RiskSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)
    equipment_code = serializers.CharField(source='equipment.code', read_only=True)
    equipment_status = serializers.CharField(source='equipment.status', read_only=True)

    class Meta:
        model = MaintenanceRiskAssessment
        fields = ['id', 'equipment', 'equipment_name', 'equipment_code', 'equipment_status', 'score', 'level', 'factors', 'model_version', 'created_at']
