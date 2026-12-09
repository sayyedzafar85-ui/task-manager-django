import hmac

from django.conf import settings
from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    message = "Only admins can perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin)


class IsAdminOrAssignee(BasePermission):
    message = "You can only update tasks assigned to you."

    def has_object_permission(self, request, view, task):
        return request.user.is_admin or task.assigned_to_id == request.user.pk


class HasCronSecret(BasePermission):
    message = "Invalid cron secret."

    def has_permission(self, request, view):
        secret = settings.CRON_SECRET
        if not secret:
            return False
        return hmac.compare_digest(request.headers.get("Authorization", ""), f"Bearer {secret}")
