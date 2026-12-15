from rest_framework.routers import DefaultRouter

from .views import (AdaptationViewSet, AlternativeViewSet, AvailabilityViewSet, ExerciseViewSet, FeedbackViewSet, MeasurementViewSet, PlanViewSet,
                    ProgressViewSet, RecoveryViewSet, SessionViewSet)

router = DefaultRouter()
router.register('exercises', ExerciseViewSet, basename='exercise')
router.register('exercise-alternatives', AlternativeViewSet, basename='exercise-alternative')
router.register('workout-plans', PlanViewSet, basename='workout-plan')
router.register('workout-progress', ProgressViewSet, basename='workout-progress')
router.register('recovery', RecoveryViewSet, basename='recovery')
router.register('measurements', MeasurementViewSet, basename='measurement')
router.register('adaptations', AdaptationViewSet, basename='adaptation')
router.register('trainer-availability', AvailabilityViewSet, basename='trainer-availability')
router.register('sessions', SessionViewSet, basename='session')
router.register('feedback', FeedbackViewSet, basename='feedback')

urlpatterns = router.urls
