"""Operational statistics, calculated by PostgreSQL from existing records.

Visits belong to the date of their slot in Asia/Kolkata, not the date they were
booked. A rate or average without any data is None, never 0. Definitions and
limits are in docs/analytics.md.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Avg, Count, Exists, F, OuterRef, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.ai_assistant.models import AISummary
from apps.api import filter_by_date
from apps.appointments.models import Appointment, QueueEntry
from apps.appointments.services import RESCHEDULED_REASON
from apps.doctors.models import AvailabilitySlot

Status = Appointment.Status
ARRIVED = (Status.CHECKED_IN, Status.IN_PROGRESS, Status.COMPLETED)
PLANNED = (Status.BOOKED, Status.CONFIRMED)
# How rescheduling marks the appointment it replaces.
RESCHEDULED = Q(cancellation_reason=RESCHEDULED_REASON) | Q(
    cancellation_reason__startswith="Rescheduled: "
)


@dataclass(frozen=True)
class Scope:
    """Which visits to count. Views set the doctor for doctors themselves."""

    date_from: date
    date_to: date
    doctor: object = None
    department: object = None
    clinic: object = None

    def apply(self, queryset, doctor_path, date_field):
        filters = {
            doctor_path: self.doctor,
            f"{doctor_path}__department": self.department,
            f"{doctor_path}__department__clinic": self.clinic,
        }
        queryset = queryset.order_by().filter(
            **{path: value for path, value in filters.items() if value}
        )
        return filter_by_date(queryset, date_field, self.date_from, self.date_to)

    def appointments(self):
        return self.apply(
            Appointment.objects,
            "availability_slot__doctor",
            "availability_slot__start_time",
        )

    def queue_entries(self):
        return self.apply(
            QueueEntry.objects, "doctor", "appointment__availability_slot__start_time"
        )

    def slots(self):
        return self.apply(AvailabilitySlot.objects, "doctor", "start_time")

    def summaries(self):
        path = "medical_record__appointment__availability_slot__doctor"
        return self.apply(AISummary.objects, path, "created_at")


def overview(scope):
    appointments = scope.appointments()
    return {
        "date_from": scope.date_from,
        "date_to": scope.date_to,
        "summary": {
            **_visit_counts(appointments),
            **_durations(scope.queue_entries()),
            **_utilization(scope.slots()),
        },
        "documentation": _documentation(scope.summaries()),
        "daily": _daily(appointments, scope.date_from, scope.date_to),
        "statuses": _statuses(appointments),
    }


def breakdowns(scope):
    """The same visits by clinic, department and doctor. Those without are left out."""
    visits = scope.appointments()
    doctor = "availability_slot__doctor"
    counts = {
        "total": Count("pk"),
        "completed": Count("pk", filter=Q(status=Status.COMPLETED)),
        "cancelled": Count("pk", filter=Q(status=Status.CANCELLED)),
        "no_show": Count("pk", filter=Q(status=Status.NO_SHOW)),
    }

    def group(**fields):
        rows = (
            visits.values(*fields.values())
            .annotate(**counts)
            .order_by("-total", fields["name"], fields["id"])
        )
        return [
            {name: row[path] for name, path in fields.items()}
            | {name: row[name] for name in counts}
            for row in rows
        ]

    return {
        "clinics": group(
            id=f"{doctor}__department__clinic",
            name=f"{doctor}__department__clinic__name",
        ),
        "departments": group(
            id=f"{doctor}__department",
            name=f"{doctor}__department__name",
            clinic=f"{doctor}__department__clinic__name",
        ),
        "doctors": [
            {**row, "name": f"{row.pop('first_name')} {row['name']}".strip()}
            for row in group(
                id=doctor,
                name=f"{doctor}__user__last_name",
                first_name=f"{doctor}__user__first_name",
                department=f"{doctor}__department__name",
                clinic=f"{doctor}__department__clinic__name",
            )
        ],
    }


def rate(part, whole):
    return round(100 * part / whole, 1) if whole else None


def _visit_counts(appointments):
    now = timezone.now()
    counts = appointments.aggregate(
        total=Count("pk"),
        completed=Count("pk", filter=Q(status=Status.COMPLETED)),
        cancelled=Count("pk", filter=Q(status=Status.CANCELLED)),
        rescheduled=Count("pk", filter=Q(status=Status.CANCELLED) & RESCHEDULED),
        no_show=Count("pk", filter=Q(status=Status.NO_SHOW)),
        arrived=Count("pk", filter=Q(status__in=ARRIVED)),
        upcoming=Count(
            "pk",
            filter=Q(status__in=PLANNED, availability_slot__start_time__gt=now),
        ),
        unresolved=Count(
            "pk",
            filter=Q(status__in=PLANNED, availability_slot__end_time__lte=now),
        ),
    )
    arrived = counts.pop("arrived")
    return {
        **counts,
        "cancellation_rate": rate(counts["cancelled"], counts["total"]),
        "no_show_rate": rate(counts["no_show"], counts["no_show"] + arrived),
    }


def _durations(entries):
    """Averages in minutes. Times in the wrong order are left out."""
    waiting = Q(consultation_started_at__gte=F("checked_in_at"))
    consulting = Q(consultation_completed_at__gte=F("consultation_started_at"))
    result = entries.aggregate(
        waiting=Avg(
            F("consultation_started_at") - F("checked_in_at"), filter=waiting
        ),
        waiting_visits=Count("pk", filter=waiting),
        consulting=Avg(
            F("consultation_completed_at") - F("consultation_started_at"),
            filter=consulting,
        ),
        consulting_visits=Count("pk", filter=consulting),
    )
    return {
        "average_waiting_minutes": _minutes(result["waiting"]),
        "waiting_visits": result["waiting_visits"],
        "average_consultation_minutes": _minutes(result["consulting"]),
        "consultation_visits": result["consulting_visits"],
    }


def _minutes(duration):
    return None if duration is None else round(duration.total_seconds() / 60, 1)


def _utilization(slots):
    """Slots that have started: how many were used, out of those offered.

    Exists() counts a slot once, however many bookings it has had.
    """
    occupying = Appointment.objects.filter(availability_slot=OuterRef("pk")).exclude(
        status__in=Appointment.SLOT_RELEASING_STATUSES
    )
    result = (
        slots.filter(start_time__lte=timezone.now())
        .annotate(is_occupied=Exists(occupying))
        .aggregate(
            occupied_slots=Count("pk", filter=Q(is_occupied=True)),
            offered_slots=Count("pk", filter=Q(is_occupied=True) | Q(is_active=True)),
        )
    )
    return {
        **result,
        "slot_utilization": rate(result["occupied_slots"], result["offered_slots"]),
    }


def _documentation(summaries):
    """Agent runs by the date they were requested. Demo rows are left out."""
    of = AISummary.Status
    return summaries.exclude(source_fingerprint="").aggregate(
        requested=Count("pk"),
        # Includes drafts that were reviewed later.
        generated=Count(
            "pk", filter=Q(status__in=(of.GENERATED, of.APPROVED, of.REJECTED))
        ),
        approved=Count("pk", filter=Q(status=of.APPROVED)),
        rejected=Count("pk", filter=Q(status=of.REJECTED)),
        failed=Count("pk", filter=Q(status=of.FAILED)),
    )


def _daily(appointments, date_from, date_to):
    """One row for every date, including those without visits."""
    rows = (
        appointments.annotate(date=TruncDate("availability_slot__start_time"))
        .values("date")
        .annotate(
            total=Count("pk"),
            completed=Count("pk", filter=Q(status=Status.COMPLETED)),
            cancelled=Count("pk", filter=Q(status=Status.CANCELLED)),
            no_show=Count("pk", filter=Q(status=Status.NO_SHOW)),
        )
    )
    by_date = {row["date"]: row for row in rows}
    empty = {"total": 0, "completed": 0, "cancelled": 0, "no_show": 0}
    dates = (
        date_from + timedelta(days=n) for n in range((date_to - date_from).days + 1)
    )
    return [by_date.get(day, {"date": day, **empty}) for day in dates]


def _statuses(appointments):
    counts = dict(appointments.values_list("status").annotate(Count("pk")))
    return [{"status": value, "count": counts.get(value, 0)} for value in Status]
