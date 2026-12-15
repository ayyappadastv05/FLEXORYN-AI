from rest_framework import serializers


class ChatMessageSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    sender = serializers.IntegerField(source='sender_id')
    sender_name = serializers.CharField(source='sender.full_name')
    mine = serializers.SerializerMethodField()
    body = serializers.CharField()
    created_at = serializers.DateTimeField()
    read_at = serializers.DateTimeField(allow_null=True)

    def get_mine(self, obj) -> bool:
        return obj.sender_id == self.context['request'].user.pk


class SendSerializer(serializers.Serializer):
    client = serializers.IntegerField(required=False, help_text='Trainers only: which client to message.')
    body = serializers.CharField(max_length=1000, trim_whitespace=False)


class ThreadSerializer(serializers.Serializer):
    client = serializers.IntegerField()
    name = serializers.CharField()
    trainer = serializers.IntegerField()
    unread = serializers.IntegerField()
    last_message = serializers.CharField(allow_blank=True)
    last_at = serializers.DateTimeField(allow_null=True)
    last_from_me = serializers.BooleanField()


class ReadSerializer(serializers.Serializer):
    client = serializers.IntegerField(required=False)
