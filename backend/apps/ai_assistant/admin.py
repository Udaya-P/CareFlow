from django.contrib import admin

from apps.ai_assistant.models import AISummary


@admin.register(AISummary)
class AISummaryAdmin(admin.ModelAdmin):
    list_display = ("id", "medical_record", "status", "model_name", "reviewed_by")
    list_filter = ("status", "model_name", "created_at")
    list_select_related = ("medical_record", "reviewed_by__user")
    search_fields = ("id", "medical_record__id")
    autocomplete_fields = ("medical_record", "reviewed_by")
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False
