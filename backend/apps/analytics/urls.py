from django.urls import path

from .views import (AdminAnalyticsView, ClientAnalyticsView, InsightsView, MaintenanceAnalyticsView, ReportListView, ReportView, TrainerAnalyticsView, WorkflowView, DowntimeView)

urlpatterns = [
    path('analytics/client/', ClientAnalyticsView.as_view()),
    path('analytics/trainer/', TrainerAnalyticsView.as_view()),
    path('analytics/maintenance/', MaintenanceAnalyticsView.as_view()),
    path('analytics/admin/', AdminAnalyticsView.as_view()),
    path('analytics/insights/', InsightsView.as_view()),
    path('analytics/downtime/', DowntimeView.as_view()),
    path('analytics/workflow/', WorkflowView.as_view()),
    path('reports/', ReportListView.as_view()),
    path('reports/<str:name>/', ReportView.as_view()),
]
