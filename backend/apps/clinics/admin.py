from django.contrib import admin

from apps.clinics.models import Clinic, Department


@admin.register(Clinic)
class ClinicAdmin(admin.ModelAdmin):
    list_display = ("name", "branch_code", "city", "phone_number", "is_active")
    list_filter = ("is_active", "city")
    search_fields = ("name", "branch_code")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "clinic", "is_active")
    list_filter = ("clinic", "is_active")
    list_select_related = ("clinic",)
    search_fields = ("name", "clinic__name")
    readonly_fields = ("created_at", "updated_at")
