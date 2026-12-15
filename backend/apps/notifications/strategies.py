"""How a notification is delivered, and the factory that chooses.

See docs/design-patterns.md.
"""

import logging
from abc import ABC, abstractmethod

from django.db import IntegrityError, transaction

from apps.notifications.content import EMAIL, IN_APP

logger = logging.getLogger(__name__)


class NotificationStrategy(ABC):
    @abstractmethod
    def deliver(self, notification):
        """Deliver it inside the caller's transaction.

        Return False if this notification was already delivered this way.
        """


class InAppNotificationStrategy(NotificationStrategy):
    """Saves the notification, which makes it appear in the application."""

    def deliver(self, notification):
        try:
            with transaction.atomic():
                notification.save(force_insert=True)
        except IntegrityError as error:
            name = getattr(error.__cause__, "diag", None)
            if getattr(name, "constraint_name", "") != (
                "notification_unique_event_per_user"
            ):
                raise
            return False
        return True


class EmailNotificationStrategy(NotificationStrategy):
    """Marks a saved notification for email and queues the task that sends it.

    The mark is saved with the notification. If Redis is down after the commit,
    the regular scan for pending emails finds it.
    """

    def deliver(self, notification):
        Status = notification.EmailStatus
        if notification.email_status != Status.NONE:
            return False
        notification.email_status = Status.PENDING
        notification.save(update_fields=["email_status"])
        transaction.on_commit(lambda: queue_email(notification.pk), robust=True)
        return True


class NotificationFactory:
    """Returns the delivery strategy for a channel."""

    _strategies = {
        IN_APP: InAppNotificationStrategy,
        EMAIL: EmailNotificationStrategy,
    }

    @classmethod
    def create(cls, channel):
        try:
            return cls._strategies[channel]()
        except KeyError:
            raise ValueError(f"Unknown notification channel: {channel}") from None


def queue_email(notification_id):
    # Imported here because the tasks use the facade, which uses this module.
    from apps.notifications.tasks import send_notification_email

    try:
        send_notification_email.apply_async([str(notification_id)], retry=False)
    except Exception as error:
        logger.error(
            "Could not queue the email for notification %s: %s.",
            notification_id,
            type(error).__name__,
        )
