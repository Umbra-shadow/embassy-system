from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role == 'admin'
        )


class IsAdminOrStaff(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role in ('admin', 'staff')
        )


class IsAdminOrStaffForCountry(BasePermission):
    """Staff can only access applications from their assigned country."""

    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role in ('admin', 'staff')
        )

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.role == 'admin':
            return True
        # Staff: only their country
        if hasattr(obj, 'country'):
            return obj.country == user.country
        return False
