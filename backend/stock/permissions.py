"""Who is allowed to do what. Roles: ADMIN, MANAGER, STAFF."""

from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "ADMIN"


class IsManager(BasePermission):
    """Managers and admins."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ["ADMIN", "MANAGER"]


class ReadOnlyForStaff(BasePermission):
    """Everyone logged in can read. Only managers and admins can change."""

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method == "GET":
            return True
        return request.user.role in ["ADMIN", "MANAGER"]

    def has_object_permission(self, request, view, obj):
        return obj.company_id == request.user.company_id  # never another company's object
