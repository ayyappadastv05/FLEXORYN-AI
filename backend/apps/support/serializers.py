from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import Role

from . import services
from .models import CATEGORIES, PRIORITIES, STATUSES, SupportTicket, TicketEvent, TicketMessage


class MessageSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.full_name', read_only=True, default='Removed user')
    author_role = serializers.CharField(source='author.role', read_only=True, default='')

    class Meta:
        model = TicketMessage
        fields = ['id', 'author_name', 'author_role', 'body', 'is_internal', 'created_at']


class EventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.full_name', read_only=True, default='System')

    class Meta:
        model = TicketEvent
        fields = ['id', 'kind', 'from_status', 'to_status', 'note', 'actor_name', 'created_at']


class TicketSerializer(serializers.ModelSerializer):
    requester_name = serializers.CharField(source='requester.full_name', read_only=True)
    owner_name = serializers.CharField(source='owner.full_name', read_only=True, default=None)
    category_label = serializers.CharField(source='get_category_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    overdue = serializers.SerializerMethodField()

    class Meta:
        model = SupportTicket
        fields = ['id', 'ticket_number', 'requester_name', 'category', 'category_label', 'subject', 'priority', 'status', 'status_label', 'owner', 'owner_name',
                  'due_at', 'overdue', 'created_at', 'updated_at']

    def get_overdue(self, t) -> bool:
        return services.is_overdue(t)


class TicketDetailSerializer(TicketSerializer):
    messages = serializers.SerializerMethodField()
    events = EventSerializer(many=True, read_only=True)
    can_handle = serializers.SerializerMethodField()

    class Meta(TicketSerializer.Meta):
        fields = TicketSerializer.Meta.fields + ['description', 'resolution_note', 'resolved_at', 'closed_at', 'first_response_at', 'feedback_rating', 'feedback_comment', 'messages', 'events', 'can_handle']

    @extend_schema_field(MessageSerializer(many=True))
    def get_messages(self, t):
        u = self.context['request'].user
        qs = t.messages.select_related('author')
        if not services.is_handler(u, t):
            qs = qs.filter(is_internal=False)                # the member never sees staff notes
        return MessageSerializer(qs, many=True).data

    def get_can_handle(self, t) -> bool:
        return services.is_handler(self.context['request'].user, t)


class CreateTicketSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=CATEGORIES)
    subject = serializers.CharField(min_length=5, max_length=140)
    description = serializers.CharField(min_length=10, max_length=3000)


class ReplySerializer(serializers.Serializer):
    body = serializers.CharField(max_length=3000)
    is_internal = serializers.BooleanField(required=False, default=False)


class StatusSerializer(serializers.Serializer):
    to = serializers.ChoiceField(choices=STATUSES)
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default='')


class AssignSerializer(serializers.Serializer):
    owner = serializers.IntegerField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=PRIORITIES, required=False)
    due_at = serializers.DateTimeField(required=False, allow_null=True)


class TicketFeedbackSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
