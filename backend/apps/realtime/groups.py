"""Channel group names, and which groups each user joins.

Group names may contain only letters, digits, hyphens, underscores and periods.
"""

from apps.accounts.authorization import active_role
from apps.accounts.models import User

ADMINS = "admins"


def user_group(user_id):
    return f"user.{user_id}"


def clinic_group(clinic_id):
    return f"clinic.{clinic_id}"


def groups_for(user):
    """The groups this user may join, from their current database record."""
    role = active_role(user)
    if role not in User.Role.values:
        return frozenset()
    groups = {user_group(user.pk)}
    if role == User.Role.RECEPTIONIST and user.clinic_id:
        groups.add(clinic_group(user.clinic_id))
    if role == User.Role.ADMIN:
        groups.add(ADMINS)
    return frozenset(groups)
