from django.urls import path

from .views import (CheckOutView, ClientAttendanceView, EventListView, GateQRView, GateView, GymSummaryView, ManualView, MemberPassQRView, MyAttendanceView,
                    ScanView)

urlpatterns = [
    path('attendance/me/', MyAttendanceView.as_view()),
    path('attendance/me/pass-qr/', MemberPassQRView.as_view()),
    path('attendance/scan/', ScanView.as_view()),
    path('attendance/check-out/', CheckOutView.as_view()),
    path('attendance/gate/', GateView.as_view()),
    path('attendance/gate/qr/<str:direction>/', GateQRView.as_view()),
    path('attendance/manual/', ManualView.as_view()),
    path('attendance/summary/', GymSummaryView.as_view()),
    path('attendance/events/', EventListView.as_view()),
    path('attendance/clients/<int:pk>/', ClientAttendanceView.as_view()),
]
