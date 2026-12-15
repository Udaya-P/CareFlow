"""Celery tasks. Arguments are only IDs and times, because brokers store them."""

import logging
from datetime import datetime, timedelta

from celery import shared_task
from django.utils import timezone

from apps.notifications import email, reminders
from apps.notifications.models import Notification

logger = logging.getLogger(__name__)

# Each delay is shorter than email.CLAIM_TIMEOUT.
RETRY_DELAYS = (30, 60, 120, 240, 480)
RESEND_AFTER = timedelta(minutes=2)
GIVE_UP_AFTER = timedelta(hours=24)
RESEND_LIMIT = 200


@shared_task(bind=True, max_retries=len(RETRY_DELAYS))
def send_notification_email(self, notification_id, previous_claim=None):
    """Send one email. Running it twice does not send it twice."""
    if previous_claim:
        previous_claim = datetime.fromisoformat(previous_claim)
    claimed_at = email.claim(notification_id, previous_claim)
    if claimed_at is None:
        return
    try:
        status = email.send(notification_id)
    except email.TemporaryEmailError as error:
        attempt = self.request.retries
        if attempt < self.max_retries:
            logger.warning(
                "The email for %s will be tried again: %s.", notification_id, error
            )
            # The claim stays, so no other worker starts on it meanwhile.
            raise self.retry(
                args=[notification_id, claimed_at.isoformat()],
                countdown=RETRY_DELAYS[attempt],
                exc=None,
            ) from None
        logger.error("The email for %s failed: %s.", notification_id, error)
        status = email.EmailStatus.FAILED
    email.finish(notification_id, claimed_at, status)


@shared_task
def create_due_reminders():
    created = reminders.create_due()
    if created:
        logger.info("Created %d appointment reminders.", created)


@shared_task
def resend_pending_emails():
    """Queue emails that were lost, and give up on those that are too old.

    Emails are lost when Redis is down after a booking or a worker crashes.
    """
    now = timezone.now()
    email.available().filter(created_at__lt=now - GIVE_UP_AFTER).update(
        email_status=Notification.EmailStatus.FAILED
    )
    lost = email.available().filter(created_at__lt=now - RESEND_AFTER)
    for notification_id in lost.order_by("created_at").values_list("pk", flat=True)[
        :RESEND_LIMIT
    ]:
        send_notification_email.apply_async([str(notification_id)], retry=False)
