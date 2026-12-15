from django.urls import path

from .views import AuditLogListView, SettingDetailView, SettingsView

urlpatterns = [
    path('admin/audit-logs/', AuditLogListView.as_view()),
    path('admin/settings/', SettingsView.as_view()),
    path('admin/settings/<str:key>/', SettingDetailView.as_view()),
]
