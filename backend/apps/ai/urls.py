from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AIStatusView, InsightViewSet, ChatHistoryView, ChatView, KnowledgeViewSet, ManualViewSet

router = DefaultRouter()
router.register('knowledge', KnowledgeViewSet, basename='knowledge')
router.register('ai/insights', InsightViewSet, basename='insight')
router.register('manuals', ManualViewSet, basename='manual')

urlpatterns = [
    path('ai/chat/', ChatView.as_view()),
    path('ai/chat/history/', ChatHistoryView.as_view()),
    path('ai/status/', AIStatusView.as_view()),
] + router.urls
