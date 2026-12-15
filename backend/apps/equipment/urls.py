from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import EquipmentViewSet, ScanCodeUsageView, ScanCodeView, ScanUsageView, ScanView

router = DefaultRouter()
router.register('equipment', EquipmentViewSet, basename='equipment')

urlpatterns = [
    path('scan/<str:token>/', ScanView.as_view()),
    path('scan/<str:token>/usage/', ScanUsageView.as_view()),
    path('scan-code/<str:code>/', ScanCodeView.as_view()),
    path('scan-code/<str:code>/usage/', ScanCodeUsageView.as_view()),
] + router.urls
