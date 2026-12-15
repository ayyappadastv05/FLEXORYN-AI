from django.conf import settings
from django.db import models

from apps.core.models import TimeStamped
from apps.core.validators import random_upload_path, validate_document_upload
from apps.equipment.constants import EQUIPMENT_TYPES


class ChatHistory(models.Model):
    """One row per message so a conversation can be replayed, rate-limited and audited."""
    class Speaker(models.TextChoices):
        USER = 'user', 'User'
        ASSISTANT = 'assistant', 'Assistant'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_messages')
    speaker = models.CharField(max_length=10, choices=Speaker.choices)
    content = models.TextField(max_length=4000)
    source = models.CharField(max_length=12, blank=True)        # gemini, rules or safety (fixed safety reply)
    citations = models.JSONField(default=list, blank=True)       # [{"type": "article", "id": 3, "title": "..."}]
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'chat_history'
        ordering = ['created_at', 'id']
        indexes = [models.Index(fields=['user', 'created_at'])]


class KnowledgeArticle(TimeStamped):
    class Category(models.TextChoices):
        NUTRITION = 'nutrition', 'Nutrition'
        SUPPLEMENTS = 'supplements', 'Supplements'
        RECOVERY = 'recovery', 'Recovery'
        TECHNIQUE = 'technique', 'Exercise technique'
        SAFETY = 'safety', 'Gym safety'
        GYM = 'gym', 'Gym information'

    title = models.CharField(max_length=160)
    category = models.CharField(max_length=15, choices=Category.choices, db_index=True)
    body = models.TextField()
    is_published = models.BooleanField(default=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        db_table = 'knowledge_articles'
        ordering = ['category', 'title']


class ManualDocument(TimeStamped):
    title = models.CharField(max_length=160)
    equipment_type = models.CharField(max_length=30, choices=EQUIPMENT_TYPES, blank=True, db_index=True)
    brand = models.CharField(max_length=80, blank=True)
    file = models.FileField(upload_to=random_upload_path('manuals'), validators=[validate_document_upload])
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    chunk_count = models.PositiveIntegerField(default=0)
    status_note = models.CharField(max_length=200, blank=True)  # e.g. a scanned PDF with no text layer

    class Meta:
        db_table = 'manual_documents'
        ordering = ['-created_at']


class ManualChunk(models.Model):
    document = models.ForeignKey(ManualDocument, on_delete=models.CASCADE, related_name='chunks')
    position = models.PositiveIntegerField()
    text = models.TextField()

    class Meta:
        db_table = 'manual_chunks'
        ordering = ['document', 'position']
        indexes = [models.Index(fields=['document', 'position'])]


class ProgressInsight(TimeStamped):
    """A written summary of how a member's recent training, habits and measurements line up.
    It describes what the records show. It does not diagnose, predict body change, read photos or give medical advice.
    The producer ('rules' or 'gemini') is recorded, the records it used are counted, and a trainer can review it."""
    class Review(models.TextChoices):
        PENDING = 'pending', 'Waiting for trainer review'
        REVIEWED = 'reviewed', 'Reviewed by trainer'
        DISMISSED = 'dismissed', 'Dismissed by trainer'

    client = models.ForeignKey('accounts.ClientProfile', on_delete=models.CASCADE, related_name='insights')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    period_start = models.DateField()
    period_end = models.DateField()
    provider = models.CharField(max_length=12, default='rules')              # rules or gemini
    summary = models.TextField()
    findings = models.JSONField(default=list)                                # [{"area", "text", "tone"}]
    suggestions = models.JSONField(default=list)
    source_records = models.JSONField(default=dict)                          # how many records of each kind were used
    limitations = models.JSONField(default=list)
    includes_private = models.BooleanField(default=False, help_text='Built partly from measurements or recovery notes the member has to share before a trainer may see this insight.')
    review_status = models.CharField(max_length=10, choices=Review.choices, default=Review.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    trainer_comment = models.CharField(max_length=600, blank=True)

    class Meta:
        db_table = 'progress_insights'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['client', 'created_at'])]
