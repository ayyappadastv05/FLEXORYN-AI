from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ClientNutritionView, FoodsView, HydrationLogViewSet, MealLogViewSet, MyNutritionView, NutritionPlanViewSet, ProgressPhotoViewSet

router = DefaultRouter()
router.register('progress-photos', ProgressPhotoViewSet, basename='progress-photo')
router.register('nutrition/plans', NutritionPlanViewSet, basename='nutrition-plan')
router.register('nutrition/meal-logs', MealLogViewSet, basename='meal-log')
router.register('nutrition/hydration', HydrationLogViewSet, basename='hydration-log')

urlpatterns = [
    path('nutrition/me/', MyNutritionView.as_view()),
    path('nutrition/foods/', FoodsView.as_view()),
    path('nutrition/clients/<int:pk>/', ClientNutritionView.as_view()),
    path('', include(router.urls)),
]
