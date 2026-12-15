from django.http import Http404
from rest_framework.permissions import BasePermission, IsAuthenticated

from apps.accounts.authorization import SCOPES, active_role
from apps.accounts.models import User


class HasRole(BasePermission):
    """Base class. Use one of the role classes below."""

    role = None

    def has_permission(self, request, view):
        # JWTAuthentication loads request.user from the database every time,
        # so a role change applies to tokens that were already issued.
        return self.role is not None and active_role(request.user) == self.role


class NoAccess(HasRole):
    """Refuses everyone, because it has no role."""


class IsPatient(HasRole):
    role = User.Role.PATIENT


class IsDoctor(HasRole):
    role = User.Role.DOCTOR


class IsReceptionist(HasRole):
    role = User.Role.RECEPTIONIST


class IsAdmin(HasRole):
    """The application's ADMIN role, not Django's is_staff or is_superuser."""

    role = User.Role.ADMIN


# Role rules for each viewset action. An action not listed is refused. This is
# not a docstring, because Swagger would show it as an endpoint description.
class ActionPermissionsMixin:
    permissions_by_action = {}

    def get_permissions(self):
        # self.action is None for methods the URL does not support, which
        # become a 405 for logged-in users.
        default = [IsAuthenticated] if self.action is None else [NoAccess]
        classes = self.permissions_by_action.get(self.action, default)
        return [permission() for permission in [*classes, IsInUserScope]]


class IsInUserScope(IsAuthenticated):
    """Allow only objects in the user's scoped queryset.

    List it separately in permission_classes instead of combining it with |.
    It does not protect list or create operations, which have no object.
    """

    def has_object_permission(self, request, view, obj):
        scope = SCOPES.get(type(obj))
        if scope is None:
            return False
        if not scope(request.user).filter(pk=obj.pk).exists():
            # Do not reveal that another user's record exists.
            raise Http404
        return True
