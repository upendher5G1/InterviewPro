from rest_framework.permissions import BasePermission

from .models import Role


class HasRole(BasePermission):
    """Role check against the database row, never against a claim inside the token."""

    allowed_roles: tuple = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role in self.allowed_roles)


class IsCandidate(HasRole):
    allowed_roles = (Role.CANDIDATE,)


class IsRecruiter(HasRole):
    allowed_roles = (Role.RECRUITER,)


class IsAdminRole(HasRole):
    allowed_roles = (Role.ADMIN,)
