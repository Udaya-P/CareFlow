from django.contrib import admin

from apps.medical_records.models import MedicalRecord, Prescription


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "appointment", "created_at", "updated_at")
    list_filter = (
        "appointment__availability_slot__doctor__department__clinic",
        "created_at",
    )
    list_select_related = ("appointment",)
    search_fields = ("id", "appointment__id")
    autocomplete_fields = ("appointment",)
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "medical_record", "created_at")
    list_filter = ("created_at",)
    list_select_related = ("medical_record",)
    search_fields = ("id", "medical_record__id")
    autocomplete_fields = ("medical_record",)
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False
