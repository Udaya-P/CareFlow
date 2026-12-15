from django.contrib import admin

from apps.notifications.models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "notification_type",
        "is_read",
        "email_status",
        "created_at",
    )
    list_filter = ("notification_type", "is_read", "email_status", "created_at")
    list_select_related = ("user",)
    search_fields = ("id", "user__username", "user__email")
    autocomplete_fields = ("user", "appointment")
    readonly_fields = ("created_at", "event_key", "email_status", "email_claimed_at")
