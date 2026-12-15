from contextlib import contextmanager

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from rest_framework.exceptions import (
    AuthenticationFailed,
    PermissionDenied,
    ValidationError,
)
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from apps.accounts.models import Patient, User


def lock_active_user(user_id):
    """Lock and return an active user's current row. Call inside a transaction.

    Login, refresh, logout and password changes all take this lock first, so
    they run one at a time for each user.
    """
    user = (
        User.objects.select_for_update(no_key=True)
        .filter(pk=user_id, is_active=True)
        .first()
    )
    if user is None:
        raise AuthenticationFailed("This account is not available.")
    return user


def reload_actor(user):
    """Re-read the acting user after waiting for a lock.

    The account may have been deactivated or given another role meanwhile.
    """
    current = User.objects.filter(pk=user.pk, is_active=True).first()
    if current is None or current.role != user.role:
        raise PermissionDenied("Your account has changed. Log in again.")
    return current


def register_patient(*, password, **account_fields):
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                password=password, role=User.Role.PATIENT, **account_fields
            )
            Patient.objects.create(user=user)
    except IntegrityError as error:
        # Another request can take the username after the serializer checks it.
        if error.__cause__.diag.constraint_name != "accounts_user_username_key":
            raise
        raise ValidationError(
            {"username": ["A user with that username already exists."]}
        ) from None
    return user


def issue_refresh_token(authenticated_user):
    """Issue a refresh token for a user whose password was just checked."""
    with transaction.atomic():
        user = lock_active_user(authenticated_user.pk)
        if user.password != authenticated_user.password:
            raise AuthenticationFailed("The password has changed. Log in again.")
        return RefreshToken.for_user(user)


@contextmanager
def locked_refresh_token(raw_token):
    """Yield a valid refresh token while holding its user's row lock."""
    # This first check only finds which user to lock.
    user_id = RefreshToken(raw_token)[api_settings.USER_ID_CLAIM]
    with transaction.atomic():
        user = lock_active_user(user_id)
        # The token may have been revoked while waiting, so check it again.
        token = RefreshToken(raw_token)
        # Simple JWT compares the password fingerprint for access tokens only.
        if not constant_time_compare(
            token.get(api_settings.REVOKE_TOKEN_CLAIM, ""),
            get_md5_hash_password(user.password),
        ):
            raise AuthenticationFailed("The password has changed. Log in again.")
        yield token


def revoke_refresh_token(raw_token, requesting_user=None):
    with locked_refresh_token(raw_token) as token:
        if requesting_user and token[api_settings.USER_ID_CLAIM] != str(
            requesting_user.pk
        ):
            raise PermissionDenied("This refresh token belongs to another user.")
        token.blacklist()


def change_password(user, old_password, new_password):
    """Change a password and revoke every refresh token the user holds."""
    with transaction.atomic():
        user = lock_active_user(user.pk)
        if not user.check_password(old_password):
            raise ValidationError({"old_password": ["The password is incorrect."]})
        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])

        active_tokens = OutstandingToken.objects.filter(
            user=user, expires_at__gt=timezone.now(), blacklistedtoken=None
        )
        BlacklistedToken.objects.bulk_create(
            BlacklistedToken(token=token) for token in active_tokens
        )
