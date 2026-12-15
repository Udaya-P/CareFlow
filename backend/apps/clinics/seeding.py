"""Helpers shared by the seed_initial and seed_demo commands."""

from contextlib import contextmanager
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics import seed_data
from apps.doctors.models import Doctor

SUNDAY = 6
SESSIONS = [(time(9), time(12)), (time(14), time(17))]
SLOT_LENGTH = timedelta(minutes=30)


def require_debug(command_name):
    if not settings.DEBUG:
        raise CommandError(
            f"{command_name} is for development only. It needs DJANGO_DEBUG=True."
        )


@contextmanager
def save_all_or_nothing():
    try:
        with transaction.atomic():
            yield
    except ValidationError as error:
        raise CommandError(f"Nothing was saved. {' '.join(error.messages)}") from error
    except IntegrityError as error:
        # PostgreSQL's message can contain the whole row, including the
        # password hash, so report only the constraint.
        diagnostics = getattr(error.__cause__, "diag", None)
        constraint = getattr(diagnostics, "constraint_name", None) or "unknown"
        raise CommandError(
            f"Nothing was saved. A record violated the constraint {constraint}."
        ) from None


def check_password_strength(variable_name, password):
    try:
        validate_password(password)
    except ValidationError as error:
        raise CommandError(
            f"{variable_name} is too weak. {' '.join(error.messages)}"
        ) from None


def create_user(username, email, password, **fields):
    if User.objects.filter(
        Q(username__iexact=username) | Q(email__iexact=email)
    ).exists():
        raise CommandError(
            f"Nothing was saved. The username {username} or its email address "
            "already belongs to another account."
        )
    user = User(username=username, email=email, **fields)
    user.set_password(password)
    user.full_clean()
    user.save()
    return user


def registration_number(clinic_code, department_code, position):
    return f"CF-DOC-{clinic_code}-{department_code}-{position:02d}"


def seeded_registration_numbers():
    return [
        registration_number(clinic_code, department_code, position)
        for (clinic_code, department_code), people in seed_data.DOCTORS.items()
        for position in range(1, len(people) + 1)
    ]


def receptionist_username(clinic):
    return f"reception.{clinic['area'].lower()}"


def active_seeded_doctors():
    return Doctor.objects.filter(
        registration_number__in=seeded_registration_numbers(),
        is_available=True,
        user__is_active=True,
        department__is_active=True,
        department__clinic__is_active=True,
    )


def slot_times_on(date):
    """Return the (start, end) of every standard slot on a date."""
    if date.weekday() == SUNDAY:
        return []
    clinic_timezone = timezone.get_default_timezone()
    slot_times = []
    for opens, closes in SESSIONS:
        start = datetime.combine(date, opens, tzinfo=clinic_timezone)
        session_end = datetime.combine(date, closes, tzinfo=clinic_timezone)
        while start < session_end:
            slot_times.append((start, start + SLOT_LENGTH))
            start += SLOT_LENGTH
    return slot_times
