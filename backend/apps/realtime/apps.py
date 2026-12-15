from django.apps import AppConfig


class RealtimeConfig(AppConfig):
    name = "apps.realtime"

    def ready(self):
        from django.conf import settings
        from django.db.models.signals import post_save

        from apps.realtime.broadcast import broadcast_events, request_session_check
        from apps.realtime.publisher import publisher

        publisher.subscribe(broadcast_events)
        post_save.connect(
            request_session_check,
            sender=settings.AUTH_USER_MODEL,
            dispatch_uid="realtime-session-check",
        )
