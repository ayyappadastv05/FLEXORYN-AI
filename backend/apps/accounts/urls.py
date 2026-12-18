from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (AuthConfigView, ChangePasswordView, ClientViewSet, DemoLoginView, GoogleLoginView, LoginView, LogoutView, MeView, OtpRegisterRequestView, OtpRegisterView,
                    OtpRequestView, OtpVerifyView, RefreshView, RegisterView, TrainerViewSet, UserViewSet)

router = DefaultRouter()
router.register('users', UserViewSet, basename='user')
router.register('clients', ClientViewSet, basename='client')
router.register('trainers', TrainerViewSet, basename='trainer')

urlpatterns = [
    path('auth/register/', RegisterView.as_view()),
    path('auth/login/', LoginView.as_view()),
    path('auth/google/', GoogleLoginView.as_view()),
    path('auth/config/', AuthConfigView.as_view()),
    path('auth/otp/request/', OtpRequestView.as_view()),
    path('auth/otp/verify/', OtpVerifyView.as_view()),
    path('auth/otp/register/request/', OtpRegisterRequestView.as_view()),
    path('auth/otp/register/', OtpRegisterView.as_view()),
    path('auth/demo-login/', DemoLoginView.as_view()),
    path('auth/refresh/', RefreshView.as_view()),
    path('auth/logout/', LogoutView.as_view()),
    path('auth/change-password/', ChangePasswordView.as_view()),
    path('me/', MeView.as_view()),
] + router.urls
