from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.ai_assistant import views

router = SimpleRouter(use_regex_path=False)
router.register("ai-summaries", views.AISummaryViewSet, basename="ai-summary")

urlpatterns = [
    path(
        "medical-records/<uuid:record_id>/ai-summaries/",
        views.RecordSummaryViewSet.as_view({"get": "list", "post": "create"}),
        name="medical-record-ai-summaries",
    ),
    *router.urls,
]
