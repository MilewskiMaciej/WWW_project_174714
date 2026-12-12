from rest_framework import permissions


class IsAdminOrReadOnly(permissions.BasePermission):
    message = "Tylko administratorzy systemu mogą dodawać sceny koncertowe."
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)

class IsOrganizerOrReadOnly(permissions.BasePermission):
    message = "Tylko organizator może dokonywać zmian w koncercie."
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        
        if request.user.is_staff:
            return True

        return obj.organizer == request.user
