from django.contrib import admin

from apps.ai_assistant.models import AISummary


@admin.register(AISummary)
class AISummaryAdmin(admin.ModelAdmin):
    list_display = ("id", "medical_record", "status", "model_name", "reviewed_by")
    list_filter = ("status", "model_name", "created_at")
    list_select_related = ("medical_record", "reviewed_by__user")
    search_fields = ("id", "medical_record__id")
    # Summaries are for the assigned doctor, so Admin shows only their state.
    fields = (
        "medical_record",
        "status",
        "failure_code",
        "model_name",
        "reviewed_by",
        "reviewed_at",
        "generated_at",
        "run_count",
        "created_at",
        "updated_at",
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
