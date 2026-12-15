from rest_framework import serializers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from apps.core.validators import validate_document_upload

from .models import ProgressInsight, ChatHistory, KnowledgeArticle, ManualChunk, ManualDocument


class ChatInSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=1000, trim_whitespace=True)


class ChatHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatHistory
        fields = ['id', 'speaker', 'content', 'source', 'citations', 'created_at']


class KnowledgeSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source='get_category_display', read_only=True)
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeArticle
        fields = ['id', 'title', 'category', 'category_label', 'body', 'is_published', 'updated_at', 'disclaimer']

    @extend_schema_field(OpenApiTypes.STR)
    def get_disclaimer(self, obj):
        if obj.category in ('nutrition', 'supplements', 'recovery'):
            return 'General information only. It is not medical or dietetic advice. Ask a doctor or registered dietitian about your own needs.'
        return ''


class ManualSerializer(serializers.ModelSerializer):
    equipment_type_label = serializers.CharField(source='get_equipment_type_display', read_only=True)
    uploaded_by_name = serializers.CharField(source='uploaded_by.full_name', read_only=True, default=None)
    file = serializers.FileField(write_only=True, validators=[validate_document_upload])

    class Meta:
        model = ManualDocument
        fields = ['id', 'title', 'equipment_type', 'equipment_type_label', 'brand', 'file', 'chunk_count', 'status_note', 'uploaded_by_name', 'created_at']
        read_only_fields = ['chunk_count', 'status_note']


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=600)
    equipment_type = serializers.CharField(required=False, allow_blank=True)


class InsightSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.full_name', read_only=True, default=None)
    review_label = serializers.CharField(source='get_review_status_display', read_only=True)

    class Meta:
        model = ProgressInsight
        fields = ['id', 'client', 'client_name', 'period_start', 'period_end', 'provider', 'summary', 'findings', 'suggestions', 'source_records', 'limitations',
                  'includes_private', 'review_status', 'review_label', 'reviewed_by_name', 'reviewed_at', 'trainer_comment', 'created_at']
        read_only_fields = fields


class InsightRequestSerializer(serializers.Serializer):
    client = serializers.IntegerField(required=False)
    days = serializers.IntegerField(required=False, default=30, min_value=7, max_value=90)


class InsightReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=['reviewed', 'dismissed'])
    comment = serializers.CharField(max_length=600, required=False, allow_blank=True, default='')
