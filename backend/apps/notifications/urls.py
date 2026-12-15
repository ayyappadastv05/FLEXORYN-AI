from django.urls import path

from .views import BroadcastView, DeliveryLogView, PreferencesView, MarkAllReadView, MarkReadView, NotificationListView, SentBroadcastsView, UnreadCountView

urlpatterns = [
    path('notifications/', NotificationListView.as_view()),
    path('notifications/unread-count/', UnreadCountView.as_view()),
    path('notifications/read-all/', MarkAllReadView.as_view()),
    path('notifications/<int:pk>/read/', MarkReadView.as_view()),
    path('notifications/preferences/', PreferencesView.as_view()),
    path('notifications/delivery-log/', DeliveryLogView.as_view()),
    path('admin/notifications/broadcast/', BroadcastView.as_view()),
    path('admin/notifications/broadcasts/', SentBroadcastsView.as_view()),
]
