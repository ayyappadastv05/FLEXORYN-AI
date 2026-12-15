from django.urls import path

from .views import (AssignmentDetailView, AssignmentsView, ConsentView, ExercisesView, OverviewView, SessionDetailView, SessionsView, SettingsView,
                    TrainerClientView)

urlpatterns = [
    path('home-workout/exercises/', ExercisesView.as_view()),
    path('home-workout/overview/', OverviewView.as_view()),
    path('home-workout/settings/', SettingsView.as_view()),
    path('home-workout/consent/', ConsentView.as_view()),
    path('home-workout/sessions/', SessionsView.as_view()),
    path('home-workout/sessions/<int:pk>/', SessionDetailView.as_view()),
    path('home-workout/assignments/', AssignmentsView.as_view()),
    path('home-workout/assignments/<int:pk>/', AssignmentDetailView.as_view()),
    path('home-workout/trainer/client/', TrainerClientView.as_view()),
]
