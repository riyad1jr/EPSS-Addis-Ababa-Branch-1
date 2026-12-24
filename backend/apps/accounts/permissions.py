from rest_framework.permissions import BasePermission, SAFE_METHODS

class IsDemandOfficer(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and (u.role == 'DEMAND_OFFICER' or u.is_superuser))

class IsStoreManagerLeader(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and (u.role == 'STORE_MANAGER_LEADER' or u.is_superuser))

class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and (getattr(u, 'role', None) == 'ADMIN' or u.is_superuser))

class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        u = request.user
        return bool(u and u.is_authenticated and (getattr(u, 'role', None) == 'ADMIN' or u.is_superuser))
