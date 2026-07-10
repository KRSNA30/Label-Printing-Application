"""Phase 6: Role-based access control."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth.session import UserContext, get_session_manager
from app.database.models import Role, RolePermission, User

ADMIN_ROLE = "admin"
STANDARD_ROLE = "standard"


class PermissionChecker:
    def __init__(self, session: Session) -> None:
        self._session = session

    def load_user_permissions(self, user_id: int) -> list[str]:
        user = self._session.scalar(
            select(User)
            .options(
                joinedload(User.role)
                .joinedload(Role.permissions)
                .joinedload(RolePermission.permission)
            )
            .where(User.id == user_id)
        )
        if user is None or user.role is None:
            return []
        return [rp.permission.code for rp in user.role.permissions if rp.permission]

    def build_user_context(self, user: User) -> UserContext:
        permissions = self.load_user_permissions(user.id)
        return UserContext(
            user_id=user.id,
            username=user.username,
            role_name=user.role.name if user.role else "unknown",
            permissions=permissions,
            is_bootstrap=user.is_bootstrap,
            is_obsolete=user.is_obsolete,
        )

    def has_permission(self, user: UserContext | None, permission: str) -> bool:
        if user is None:
            return False
        if user.is_obsolete:
            return False
        if user.is_bootstrap:
            return True
        return permission in user.permissions

    def require_permission(self, user: UserContext | None, permission: str) -> None:
        if not self.has_permission(user, permission):
            raise PermissionError(f"Permission denied: {permission}")

    def is_admin(self, user: UserContext | None) -> bool:
        return user is not None and user.role_name == ADMIN_ROLE

    def can_manage_users(self, user: UserContext | None) -> bool:
        """Bootstrap and Admin can manage users."""
        if user is None:
            return False
        if user.is_bootstrap:
            return True
        return self.is_admin(user) and self.has_permission(user, "create_user")

    def can_view_all_logs(self, user: UserContext | None) -> bool:
        """Bootstrap and Admin can view all audit logs."""
        if user is None:
            return False
        if user.is_bootstrap:
            return True
        return self.is_admin(user) and self.has_permission(user, "view_logs")

    def can_view_own_logs(self, user: UserContext | None) -> bool:
        if user is None:
            return False
        return self.can_view_all_logs(user) or self.has_permission(user, "view_own_logs")

    def can_print(self, user: UserContext | None) -> bool:
        if user is None:
            return False
        return self.has_permission(user, "print_labels")


def has_permission(permission: str) -> bool:
    sm = get_session_manager()
    user = sm.current_user
    if user is None or not sm.is_authenticated():
        return False
    if user.is_bootstrap:
        return True
    return permission in user.permissions
