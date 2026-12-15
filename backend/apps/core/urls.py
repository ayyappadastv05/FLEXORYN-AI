from django.urls import include, path

from .views import HealthView, PermissionMatrixView

urlpatterns = [
    path('health/', HealthView.as_view()),
    path('admin/permission-matrix/', PermissionMatrixView.as_view()),
    path('', include('apps.accounts.urls')),
    path('', include('apps.audit.urls')),
    path('', include('apps.notifications.urls')),
    path('', include('apps.memberships.urls')),
    path('', include('apps.equipment.urls')),
    path('', include('apps.maintenance.urls')),
    path('', include('apps.workouts.urls')),
    path('', include('apps.ai.urls')),
    path('', include('apps.analytics.urls')),
    path('', include('apps.attendance.urls')),
    path('', include('apps.wellness.urls')),
    path('', include('apps.support.urls')),
    path('', include('apps.chat.urls')),
    path('', include('apps.homeworkout.urls')),
]
