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


class IsPatient(HasRole):
    role = User.Role.PATIENT


class IsDoctor(HasRole):
    role = User.Role.DOCTOR


class IsReceptionist(HasRole):
    role = User.Role.RECEPTIONIST


class IsAdmin(HasRole):
    """The application's ADMIN role, not Django's is_staff or is_superuser."""

    role = User.Role.ADMIN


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
