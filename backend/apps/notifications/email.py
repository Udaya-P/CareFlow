"""Sends one email for a notification.

A worker first claims the email with a single UPDATE, so two workers cannot
send it together. A claim that is too old was left by a worker that stopped,
and another can take it. If a worker stops after the mail server accepts the
message but before SENT is saved, the patient receives it twice.
"""

import logging
import smtplib
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.utils import timezone

from apps.notifications import content
from apps.notifications.models import Notification

logger = logging.getLogger(__name__)

EmailStatus = Notification.EmailStatus
# Must be longer than sending takes and longer than every retry delay.
CLAIM_TIMEOUT = timedelta(minutes=10)

# These print, store or drop messages. Every other backend really sends.
LOCAL_BACKENDS = {
    f"django.core.mail.backends.{name}.EmailBackend"
    for name in ("console", "dummy", "filebased", "locmem")
}
# Reserved for documentation and tests. Seeded accounts use example.com.
RESERVED_DOMAINS = ("example.com", "example.net", "example.org")
RESERVED_ENDINGS = (".example", ".invalid", ".localhost", ".test")


class TemporaryEmailError(Exception):
    """Sending failed in a way that may work later."""


def available():
    """Pending emails that nobody is working on."""
    abandoned = timezone.now() - CLAIM_TIMEOUT
    return Notification.objects.filter(email_status=EmailStatus.PENDING).filter(
        Q(email_claimed_at=None) | Q(email_claimed_at__lte=abandoned)
    )


def claim(notification_id, previous_claim=None):
    """Return the time of the new claim, or None if another worker has it.

    A retry passes its previous claim to continue with the same email.
    """
    now = timezone.now()
    if previous_claim:
        emails = Notification.objects.filter(
            email_status=EmailStatus.PENDING, email_claimed_at=previous_claim
        )
    else:
        emails = available()
    claimed = emails.filter(pk=notification_id).update(email_claimed_at=now)
    return now if claimed else None


def finish(notification_id, claimed_at, status):
    """Record the result, unless the claim has passed to another worker."""
    Notification.objects.filter(
        pk=notification_id, email_claimed_at=claimed_at
    ).update(email_status=status)


def send(notification_id):
    """Send a claimed email and return its final status."""
    notification = (
        Notification.objects.select_related("user").filter(pk=notification_id).first()
    )
    # Read last, so that the status is as fresh as possible.
    appointment = (
        content.with_details(content.Appointment.objects)
        .filter(pk=notification.appointment_id)
        .first()
    )
    reason = _reason_to_skip(notification, appointment)
    if reason:
        logger.info("Skipped the email for %s: %s.", notification_id, reason)
        return EmailStatus.SKIPPED
    try:
        send_mail(
            f"CareFlow: {notification.title}",
            _body(notification, appointment),
            settings.DEFAULT_FROM_EMAIL,
            [notification.user.email],
        )
    except Exception as error:
        # Server replies can contain addresses, so log only the kind of error.
        kind = type(error).__name__
        if _is_temporary(error):
            raise TemporaryEmailError(kind) from None
        logger.error("The email for %s failed: %s.", notification_id, kind)
        return EmailStatus.FAILED
    return EmailStatus.SENT


def _reason_to_skip(notification, appointment):
    user = notification.user
    if not user.is_active or not user.email:
        return "the account is inactive or has no address"
    if settings.EMAIL_BACKEND not in LOCAL_BACKENDS:
        if not settings.EMAIL_DELIVERY_ENABLED:
            return "delivery is not enabled"
        domain = user.email.rpartition("@")[2].lower()
        if domain.endswith(RESERVED_ENDINGS) or any(
            domain == reserved or domain.endswith(f".{reserved}")
            for reserved in RESERVED_DOMAINS
        ):
            return "the address is reserved for tests"
    kind = (notification.event_key or "").partition(":")[0]
    template = content.PATIENT_TEMPLATES_BY_KIND.get(kind)
    if appointment is None or template is None:
        return "there is nothing to send"
    if appointment.status not in template.email_while:
        return "the appointment has changed"
    if appointment.availability_slot.start_time <= timezone.now():
        return "the appointment time has passed"
    return None


def _body(notification, appointment):
    values = content.details(appointment)
    return (
        f"Hello {content.display_name(notification.user)},\n\n"
        f"{notification.message}\n\n"
        f"Doctor: {values['doctor']}\n"
        f"Clinic: {values['clinic']}\n"
        f"Time: {values['time']} (India time)\n"
        f"Status: {appointment.get_status_display()}\n\n"
        "Log in to CareFlow to see or change your appointments.\n"
    )


def _is_temporary(error):
    """SMTP codes from 500 mean that trying again will not help."""
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return all(code < 500 for code, _ in error.recipients.values())
    if isinstance(error, smtplib.SMTPResponseException):
        return error.smtp_code < 500
    if isinstance(error, smtplib.SMTPNotSupportedError):
        return False
    # Includes SMTPException, timeouts and refused connections.
    return isinstance(error, OSError)
