"""Requesting, running and reviewing documentation summaries.

Every change that depends on the record locks the appointment and then the
summary. Record changes take the same appointment lock, so a record cannot
change while its summary is saved or approved. No lock is held while the model
works: a worker owns a job through `claimed_at` instead.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.http import Http404
from django.utils import timezone
from rest_framework import status as http
from rest_framework.exceptions import APIException, PermissionDenied

from apps.accounts.authorization import ai_summaries_for, medical_records_for
from apps.ai_assistant import summary as formatting
from apps.ai_assistant.models import AISummary
from apps.api import Conflict, atomic_or_conflict
from apps.appointments.services import lock_appointment
from apps.notifications.facade import notifications
from apps.realtime.events import EventType

Status = AISummary.Status
Failure = AISummary.Failure

# Must be longer than one run can take. See MAX_SECONDS in agent.py.
CLAIM_TIMEOUT = timedelta(minutes=10)
# One request runs at most twice, after a crash or an unreachable model.
MAX_RUNS = 2
REQUEUE_AFTER = timedelta(minutes=2)
GIVE_UP_AFTER = timedelta(minutes=30)
ACTIVE_MESSAGE = "A summary is already being generated for this record."
ACTIVE_CONSTRAINT = {"ai_summary_one_active_job_per_record": ACTIVE_MESSAGE}


class AIDisabled(APIException):
    status_code = http.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The documentation agent is turned off."
    default_code = "ai_disabled"


class JobLost(Exception):
    """The job was finished, or another worker has taken it over."""


class RecordChanged(Exception):
    """The record no longer matches the one that the doctor asked about."""


# Raised when the doctor can no longer reach the record.
ACCESS_LOST = (Http404, PermissionDenied)


# Doctor's requests


def request_summary(user, record_id):
    if not settings.AI_ENABLED:
        raise AIDisabled
    with atomic_or_conflict(ACTIVE_CONSTRAINT):
        record = _lock_record(user, record_id)
        if _active().filter(medical_record=record).exists():
            raise Conflict(ACTIVE_MESSAGE)
        summary = AISummary.objects.create(
            medical_record=record,
            model_name=settings.OLLAMA_MODEL,
            source_fingerprint=formatting.fingerprint(record),
        )
        _announce(EventType.DOCUMENTATION_REQUESTED, summary)
        # If Redis is down, the recovery scan queues it later.
        transaction.on_commit(lambda: _enqueue(summary.pk), robust=True)
        return summary


def edit_summary(user, summary_id, text):
    with atomic_or_conflict({}):
        summary = _lock_draft(user, summary_id)
        summary.summary_text = text
        summary.save(update_fields=["summary_text", "updated_at"])
        return summary


def approve_summary(user, summary_id):
    with atomic_or_conflict({}):
        summary = _lock_draft(user, summary_id)
        return _review(summary, Status.APPROVED, EventType.DOCUMENTATION_APPROVED)


def reject_summary(user, summary_id):
    """Any draft can be rejected, including an outdated one."""
    with atomic_or_conflict({}):
        summary = _lock_summary(user, summary_id)
        _check_is_generated(summary)
        return _review(summary, Status.REJECTED, EventType.DOCUMENTATION_REJECTED)


def why_not_reviewable(summary, current_fingerprint, newest_id):
    """Why a draft cannot be edited or approved, or an empty string."""
    if summary.status != Status.GENERATED:
        return "Only a generated draft can be changed."
    if not summary.source_fingerprint:
        return "This example was not written by the documentation agent."
    if summary.source_fingerprint != current_fingerprint:
        return "The record has changed since this draft. Generate it again."
    if summary.pk != newest_id:
        return "A newer version exists."
    return ""


def newest_summary_id(record_id):
    """Failed runs do not replace the draft before them."""
    return (
        AISummary.objects.filter(medical_record=record_id)
        .exclude(status=Status.FAILED)
        .order_by("-created_at")
        .values_list("pk", flat=True)
        .first()
    )


def _lock_record(user, record_id):
    records = medical_records_for(user).filter(pk=record_id)
    appointment_id = records.values_list("appointment_id", flat=True).first()
    if appointment_id is None:
        raise Http404
    lock_appointment(user, appointment_id)
    return records.select_related("appointment").get()


def _lock_summary(user, summary_id):
    summaries = ai_summaries_for(user).filter(pk=summary_id)
    record_id = summaries.values_list("medical_record_id", flat=True).first()
    if record_id is None:
        raise Http404
    record = _lock_record(user, record_id)
    summary = AISummary.objects.select_for_update(no_key=True).get(pk=summary_id)
    summary.medical_record = record
    return summary


def _lock_draft(user, summary_id):
    summary = _lock_summary(user, summary_id)
    reason = why_not_reviewable(
        summary,
        formatting.fingerprint(summary.medical_record),
        newest_summary_id(summary.medical_record_id),
    )
    if reason:
        raise Conflict(reason)
    return summary


def _check_is_generated(summary):
    if summary.status != Status.GENERATED:
        raise Conflict("Only a generated draft can be reviewed.")


def _review(summary, status, event_type):
    summary.status = status
    summary.reviewed_by = summary.medical_record.appointment.availability_slot.doctor
    summary.reviewed_at = timezone.now()
    summary.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
    _announce(event_type, summary)
    return summary


def _announce(event_type, summary):
    notifications.documentation_changed(event_type, summary)


# Background jobs


def _active():
    # Pending demo summaries have no fingerprint and are never run.
    return AISummary.objects.filter(status=Status.PENDING).exclude(
        source_fingerprint=""
    )


def _available():
    abandoned = timezone.now() - CLAIM_TIMEOUT
    return _active().filter(Q(claimed_at=None) | Q(claimed_at__lte=abandoned))


def _enqueue(summary_id):
    from apps.ai_assistant.tasks import write_summary

    write_summary.apply_async([str(summary_id)], retry=False)


class Job:
    """One worker's claim on one summary. The agent's only access to data.

    The record and doctor come from the claimed row, so nothing the model
    answers can point the agent at another record.
    """

    def __init__(self, summary, claimed_at):
        self.summary_id = summary.pk
        self.claimed_at = claimed_at
        self.record_id = summary.medical_record_id
        self.doctor = (
            summary.medical_record.appointment.availability_slot.doctor.user
        )

    @classmethod
    def claim(cls, summary_id):
        """Return a job, or None if it is finished or someone else has it."""
        now = timezone.now()
        claimed = (
            _available()
            .filter(pk=summary_id, run_count__lt=MAX_RUNS)
            .update(claimed_at=now, run_count=F("run_count") + 1, steps=[])
        )
        if not claimed:
            return None
        summary = AISummary.objects.select_related(
            "medical_record__appointment__availability_slot__doctor__user"
        ).get(pk=summary_id)
        return cls(summary, now)

    @property
    def can_run_again(self):
        return AISummary.objects.filter(
            pk=self.summary_id, run_count__lt=MAX_RUNS
        ).exists()

    def release(self):
        """Give up the claim, so that the job can run again."""
        self._claimed().update(claimed_at=None)

    def get_medical_record(self):
        with transaction.atomic():
            record = _lock_record(self.doctor, self.record_id)
            self._check_unchanged(self._lock(), record)
            return formatting.read_source(record)

    def report(self, step):
        with transaction.atomic():
            summary = self._lock()
            summary.steps.append(step)
            summary.save(update_fields=["steps", "updated_at"])
            _announce(EventType.DOCUMENTATION_PROGRESS, summary)

    def save_draft_summary(self, sections, observations):
        """Save a validated draft, if it still describes the record."""
        with transaction.atomic():
            record = _lock_record(self.doctor, self.record_id)
            summary = self._lock()
            self._check_unchanged(summary, record)
            summary.sections = sections
            summary.observations = observations
            summary.summary_text = formatting.render(sections)
            summary.status = Status.GENERATED
            summary.generated_at = timezone.now()
            summary.save()
            _announce(EventType.DOCUMENTATION_COMPLETED, summary)

    def fail(self, code):
        with transaction.atomic():
            summary = self._claimed().select_for_update(no_key=True).first()
            if summary:
                _fail(summary, code)

    def _claimed(self):
        return _active().filter(pk=self.summary_id, claimed_at=self.claimed_at)

    def _lock(self):
        summary = self._claimed().select_for_update(no_key=True).first()
        if summary is None:
            raise JobLost
        return summary

    def _check_unchanged(self, summary, record):
        if summary.source_fingerprint != formatting.fingerprint(record):
            raise RecordChanged


def _fail(summary, code):
    summary.status = Status.FAILED
    summary.failure_code = code
    summary.save(update_fields=["status", "failure_code", "updated_at"])
    _announce(EventType.DOCUMENTATION_FAILED, summary)


def recover():
    """Queue lost jobs again, and fail those that nobody will finish.

    It runs in the notification worker, so it also works without an AI worker.
    """
    now = timezone.now()
    for summary_id in _available().values_list("pk", flat=True):
        with transaction.atomic():
            summary = (
                _available().select_for_update(no_key=True).filter(pk=summary_id).first()
            )
            if summary is None:
                continue
            if summary.run_count >= MAX_RUNS:
                _fail(summary, Failure.INTERNAL)
            elif summary.created_at < now - GIVE_UP_AFTER:
                _fail(summary, Failure.NOT_STARTED)
            elif summary.created_at < now - REQUEUE_AFTER:
                transaction.on_commit(lambda pk=summary_id: _enqueue(pk), robust=True)

