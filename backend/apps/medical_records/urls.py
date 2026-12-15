from rest_framework.routers import SimpleRouter

from apps.medical_records import views

router = SimpleRouter(use_regex_path=False)
router.register(
    "medical-records", views.MedicalRecordViewSet, basename="medical-record"
)
router.register("prescriptions", views.PrescriptionViewSet, basename="prescription")

urlpatterns = router.urls
