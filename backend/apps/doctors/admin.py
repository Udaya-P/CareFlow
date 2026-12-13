from django.contrib import admin

from apps.doctors.models import AvailabilitySlot, Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("__str__", "specialization", "department", "is_available")
    list_filter = ("department__clinic", "is_available")
    list_select_related = ("user", "department__clinic")
    search_fields = (
        "user__username",
        "user__first_name",
        "user__last_name",
        "registration_number",
        "specialization",
    )
    autocomplete_fields = ("user", "department")
    readonly_fields = ("created_at", "updated_at")


@admin.register(AvailabilitySlot)
class AvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = ("doctor", "start_time", "end_time", "is_active")
    list_filter = ("is_active", "doctor__department__clinic", "start_time")
    list_select_related = ("doctor__user",)
    search_fields = (
        "doctor__user__username",
        "doctor__user__first_name",
        "doctor__user__last_name",
    )
    autocomplete_fields = ("doctor",)
    readonly_fields = ("created_at", "updated_at")
