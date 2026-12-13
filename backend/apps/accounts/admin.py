from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import Patient, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "clinic", "is_active", "is_staff")
    list_filter = ("role", "clinic", "is_active", "is_staff")
    list_select_related = ("clinic",)
    search_fields = ("username", "first_name", "last_name", "email", "phone_number")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        *DjangoUserAdmin.fieldsets,
        ("CareFlow", {"fields": ("role", "phone_number", "clinic")}),
        ("Record", {"fields": ("created_at", "updated_at")}),
    )
    add_fieldsets = (
        *DjangoUserAdmin.add_fieldsets,
        ("CareFlow", {"fields": ("role", "phone_number", "clinic")}),
    )


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("__str__", "user", "created_at")
    list_select_related = ("user",)
    search_fields = ("user__username", "user__first_name", "user__last_name")
    list_filter = ("created_at",)
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "updated_at")
