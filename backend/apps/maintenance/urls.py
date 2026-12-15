from rest_framework.routers import DefaultRouter

from .views import ComplaintViewSet, FaultReportViewSet, HistoryListView, RiskViewSet, ScheduleViewSet, SparePartViewSet, TaskViewSet

router = DefaultRouter()
router.register('complaints', ComplaintViewSet, basename='complaint')
router.register('faults', FaultReportViewSet, basename='fault')
router.register('tasks', TaskViewSet, basename='task')
router.register('spare-parts', SparePartViewSet, basename='sparepart')
router.register('preventive-schedules', ScheduleViewSet, basename='schedule')
router.register('maintenance-history', HistoryListView, basename='maintenance-history')
router.register('risk', RiskViewSet, basename='risk')

urlpatterns = router.urls
