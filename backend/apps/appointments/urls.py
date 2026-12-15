from rest_framework.routers import SimpleRouter

from apps.appointments import queue_views, views

router = SimpleRouter(use_regex_path=False)
router.register("appointments", views.AppointmentViewSet, basename="appointment")
router.register("queue", queue_views.QueueViewSet, basename="queue")

urlpatterns = router.urls
