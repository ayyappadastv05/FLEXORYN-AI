from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (ActiveOffersView, CreateOrderView, MembershipViewSet, MockCheckoutView, MyMembershipView, OfferViewSet, PaymentViewSet,
                    PaymentWebhookView, PlanViewSet, PublicPlansView, QuoteView, ReportFailureView, VerifyPaymentView)

router = DefaultRouter()
router.register('plans', PlanViewSet, basename='plan')
router.register('offers', OfferViewSet, basename='offer')
router.register('memberships', MembershipViewSet, basename='membership')
router.register('payments', PaymentViewSet, basename='payment')

urlpatterns = [
    path('public/plans/', PublicPlansView.as_view()),
    path('offers/active/', ActiveOffersView.as_view()),
    path('me/membership/', MyMembershipView.as_view()),
    path('payments/quote/', QuoteView.as_view()),
    path('payments/create-order/', CreateOrderView.as_view()),
    path('payments/mock-checkout/', MockCheckoutView.as_view()),
    path('payments/verify/', VerifyPaymentView.as_view()),
    path('payments/report-failure/', ReportFailureView.as_view()),
    path('payments/webhook/', PaymentWebhookView.as_view()),
] + router.urls
