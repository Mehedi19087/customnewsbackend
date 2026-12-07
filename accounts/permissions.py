from rest_framework.permissions import BasePermission

from .models import User

OWNER_EIC_ROLES = {User.Role.OWNER, User.Role.EDITOR_IN_CHIEF}
EDITOR_AND_ABOVE_ROLES = {User.Role.OWNER, User.Role.EDITOR_IN_CHIEF, User.Role.EDITOR}
NEWS_STAFF_ROLES = {
    User.Role.OWNER,
    User.Role.EDITOR_IN_CHIEF,
    User.Role.EDITOR,
    User.Role.REPORTER,
}


def _is_approved_user(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and not user.is_pending_approval
    )


class IsApprovedUser(BasePermission):
    message = "Your account must be active and approved."

    def has_permission(self, request, view):
        return _is_approved_user(request.user)


class IsOwnerOrEIC(BasePermission):
    message = "Only Owner or Editor-in-Chief can perform this action."

    def has_permission(self, request, view):
        return _is_approved_user(request.user) and request.user.role in OWNER_EIC_ROLES


class IsEditorOrAbove(BasePermission):
    message = "Only Editor, Editor-in-Chief, or Owner can perform this action."

    def has_permission(self, request, view):
        return (
            _is_approved_user(request.user)
            and request.user.role in EDITOR_AND_ABOVE_ROLES
        )


class IsNewsStaff(BasePermission):
    message = "Only newsroom staff can perform this action."

    def has_permission(self, request, view):
        return _is_approved_user(request.user) and request.user.role in NEWS_STAFF_ROLES
