from django.contrib import admin

from apps.appointments.models import Appointment, QueueEntry


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("id", "patient", "availability_slot", "status", "booked_at")
    list_filter = (
        "status",
        "availability_slot__doctor__department__clinic",
        "booked_at",
    )
    list_select_related = ("patient__user", "availability_slot__doctor__user")
    search_fields = (
        "id",
        "patient__user__username",
        "patient__user__first_name",
        "patient__user__last_name",
    )
    autocomplete_fields = ("patient", "availability_slot")
    readonly_fields = ("booked_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(QueueEntry)
class QueueEntryAdmin(admin.ModelAdmin):
    list_display = ("token_number", "queue_date", "doctor", "status", "checked_in_at")
    list_filter = ("status", "queue_date", "doctor__department__clinic")
    list_select_related = ("doctor__user",)
    search_fields = (
        "appointment__id",
        "doctor__user__username",
        "doctor__user__first_name",
        "doctor__user__last_name",
    )
    autocomplete_fields = ("appointment", "doctor")
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False
