from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import SupportMetaView, SupportStatsView, TicketViewSet

router = DefaultRouter()
router.register('support/tickets', TicketViewSet, basename='support-ticket')

urlpatterns = [
    path('support/stats/', SupportStatsView.as_view()),
    path('support/meta/', SupportMetaView.as_view()),
    path('', include(router.urls)),
]
