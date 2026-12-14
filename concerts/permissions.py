from rest_framework import permissions

from users.models import UserProfile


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

class IsOrganizerRole(permissions.BasePermission):
    message = "Tylko użytkownik z rolą Organizatora lub Administrator może tworzyć i zarządzać koncertami."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser or request.user.is_staff:
            return True
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return profile.role == UserProfile.Role.ORGANIZER