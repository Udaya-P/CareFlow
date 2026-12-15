from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.doctors import views

router = SimpleRouter(use_regex_path=False)
router.register(
    "availability-slots", views.AvailabilitySlotViewSet, basename="availability-slot"
)

urlpatterns = [
    path("doctors/", views.DoctorListView.as_view(), name="doctor-list"),
    path("doctors/<uuid:pk>/", views.DoctorDetailView.as_view(), name="doctor-detail"),
    path(
        "doctors/<uuid:pk>/availability/",
        views.DoctorAvailabilityView.as_view(),
        name="doctor-availability",
    ),
    *router.urls,
]
