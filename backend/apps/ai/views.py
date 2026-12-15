from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.audit.services import log as audit
from apps.core.exceptions import ServiceError
from apps.core.params import client_param
from apps.core.permissions import IsAnyRole, IsMaintenanceOrAdmin, IsTrainerOrAdmin, role_permission

from . import chat, gemini, insights
from .models import ProgressInsight, ChatHistory, KnowledgeArticle, ManualChunk, ManualDocument
from .retrieval import chunk_text, extract_text, search_manuals
from .serializers import (InsightRequestSerializer, InsightReviewSerializer, InsightSerializer, AskSerializer, ChatHistorySerializer, ChatInSerializer, KnowledgeSerializer, ManualSerializer)


class ChatView(APIView):
    permission_classes = [IsAnyRole]
    throttle_scope = 'ai'

    def post(self, request):
        s = ChatInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(chat.answer(request.user, s.validated_data['message']))


class ChatHistoryView(APIView):
    permission_classes = [IsAnyRole]

    def get(self, request):
        rows = ChatHistory.objects.filter(user=request.user).order_by('-created_at')[:60]
        return Response(ChatHistorySerializer(reversed(list(rows)), many=True).data)

    def delete(self, request):
        n, _ = ChatHistory.objects.filter(user=request.user).delete()
        audit(request.user, 'chat.cleared', request=request, messages=n)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AIStatusView(APIView):
    """Tells the UI honestly which engine is answering, so nobody thinks rules are a model."""
    permission_classes = [IsAnyRole]

    def get(self, request):
        left, limit = chat.remaining_today(request.user)
        return Response({'gemini_available': gemini.is_configured(), 'engine': 'gemini' if gemini.is_configured() else 'rules', 'remaining_today': left, 'daily_limit': limit,
                         'notice': 'AI answers are suggestions based on Flexoryn data. They are not medical advice.'})


class KnowledgeViewSet(viewsets.ModelViewSet):
    serializer_class = KnowledgeSerializer
    filterset_fields = ['category', 'is_published']
    search_fields = ['title', 'body']
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_permissions(self):
        return [IsAnyRole()] if self.action in ('list', 'retrieve') else [IsTrainerOrAdmin()]

    def get_queryset(self):
        qs = KnowledgeArticle.objects.all()
        return qs if self.request.user.role in (Role.TRAINER, Role.ADMIN) else qs.filter(is_published=True)

    def perform_create(self, serializer):
        audit(self.request.user, 'knowledge.created', serializer.save(author=self.request.user), self.request)

    def perform_update(self, serializer):
        audit(self.request.user, 'knowledge.updated', serializer.save(), self.request)

    def perform_destroy(self, instance):
        pk, title = instance.pk, instance.title
        instance.delete()
        audit(self.request.user, 'knowledge.deleted', ('KnowledgeArticle', pk), self.request, title=title)


class ManualViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsMaintenanceOrAdmin]
    serializer_class = ManualSerializer
    queryset = ManualDocument.objects.select_related('uploaded_by')
    filterset_fields = ['equipment_type']
    search_fields = ['title', 'brand']

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        upload = s.validated_data['file']
        upload.seek(0)
        data = upload.read()
        upload.seek(0)
        doc = ManualDocument.objects.create(uploaded_by=request.user, **{k: v for k, v in s.validated_data.items()})
        text, note = extract_text(upload.name, data)
        pieces = chunk_text(text)
        ManualChunk.objects.bulk_create([ManualChunk(document=doc, position=i, text=t) for i, t in enumerate(pieces)])
        doc.chunk_count, doc.status_note = len(pieces), note
        doc.save(update_fields=['chunk_count', 'status_note'])
        audit(request.user, 'manual.uploaded', doc, request, chunks=len(pieces))
        return Response(self.get_serializer(doc).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        audit(self.request.user, 'manual.deleted', instance, self.request)
        instance.file.delete(save=False)
        instance.delete()

    @action(detail=False, methods=['get'])
    def search(self, request):
        q = request.query_params.get('q', '').strip()
        if len(q) < 3:
            raise ServiceError('Type at least 3 characters to search the manuals.')
        found = search_manuals(q, request.query_params.get('equipment_type') or None, k=6)
        return Response([{'document': c.document.title, 'document_id': c.document_id, 'position': c.position, 'score': sc, 'text': c.text} for c, sc in found])

    @action(detail=False, methods=['post'])
    def ask(self, request):
        """Troubleshooting Q&A over the uploaded manuals. Gemini summarises the excerpts when available, otherwise the excerpts are returned as they are."""
        s = AskSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        q = s.validated_data['question']
        found = search_manuals(q, s.validated_data.get('equipment_type') or None, k=4)
        if not found:
            return Response({'answer': 'I could not find anything about that in the uploaded manuals. Check the printed manual or the manufacturer.', 'source': 'none', 'citations': []})
        cites = [{'document': c.document.title, 'document_id': c.document_id, 'position': c.position} for c, _ in found]
        if gemini.is_configured():
            try:
                numbered = '\n'.join(f'[{i}] ({c.document.title}) {c.text[:900]}' for i, (c, _) in enumerate(found, 1))
                text = gemini.generate_text('You assist gym maintenance technicians. Answer ONLY from the numbered manual excerpts, cite them like [1], and say so if they do not contain the answer. '
                                            'Always remind the technician to isolate power and follow the manufacturer\'s safety steps. Never invent part numbers or torque values.',
                                            [{'role': 'user', 'text': f'EXCERPTS:\n{numbered}\n\nQUESTION: {q}'}])
                return Response({'answer': text, 'source': 'gemini', 'citations': cites})
            except gemini.GeminiUnavailable:
                pass
        return Response({'answer': 'Matching manual excerpts (the AI summary is not available right now):\n\n' + '\n\n'.join(f'[{i}] {c.text[:600]}' for i, (c, _) in enumerate(found, 1)),
                         'source': 'excerpts', 'citations': cites})


class InsightViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Progress summaries. The member sees their own. An assigned trainer sees them too, but never one built from measurements or recovery notes the member has not shared. Administrators have no access."""
    permission_classes = [role_permission(Role.CLIENT, Role.TRAINER, name='IsClientOrTrainerOnly')]
    serializer_class = InsightSerializer
    throttle_scope = 'ai'

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):   # schema generation has no request user
            return ProgressInsight.objects.none()
        u = self.request.user
        qs = ProgressInsight.objects.select_related('client__user', 'reviewed_by')
        if u.role == Role.CLIENT:
            return qs.filter(client__user=u)
        qs = qs.filter(client__assigned_trainer__user=u).filter(Q(includes_private=False) | Q(client__share_measurements=True))
        if self.request.query_params.get('client'):
            qs = qs.filter(client_id=client_param(self.request))
        return qs

    @extend_schema(request=InsightRequestSerializer, responses=InsightSerializer)
    def create(self, request):
        from apps.accounts.models import ClientProfile
        s = InsightRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if request.user.role == Role.CLIENT:
            client, private = request.user.client_profile, True
        else:
            client = ClientProfile.objects.filter(pk=s.validated_data.get('client'), assigned_trainer__user=request.user).select_related('user').first()
            if client is None:
                raise ServiceError('Choose one of your own clients.', 403)
            private = client.share_measurements
        ins = insights.generate(client, request.user, s.validated_data['days'], include_private=private)
        audit(request.user, 'insight.generate', ins, request, provider=ins.provider)
        return Response(InsightSerializer(ins).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=InsightReviewSerializer, responses=InsightSerializer)
    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        ins = self.get_object()
        if request.user.role != Role.TRAINER:
            raise ServiceError('Only the assigned trainer reviews a summary.', 403)
        s = InsightReviewSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        ins.review_status, ins.reviewed_by, ins.reviewed_at = s.validated_data['decision'], request.user, timezone.now()
        ins.trainer_comment = s.validated_data['comment']
        ins.save()
        from apps.notifications.services import notify
        if s.validated_data['decision'] == 'reviewed':
            notify(ins.client.user, 'Your trainer reviewed your progress summary', ins.trainer_comment[:140] or 'Open it to read their note.', 'workout', '/client/insights')
        audit(request.user, 'insight.review', ins, request, decision=ins.review_status)
        return Response(InsightSerializer(ins).data)
