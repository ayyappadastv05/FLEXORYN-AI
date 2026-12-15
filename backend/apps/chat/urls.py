from django.urls import path

from .views import MessagesView, ReadView, ThreadsView, UnreadView

urlpatterns = [
    path('chat/threads/', ThreadsView.as_view()),
    path('chat/messages/', MessagesView.as_view()),
    path('chat/read/', ReadView.as_view()),
    path('chat/unread/', UnreadView.as_view()),
]
