"""User management service."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth.password import hash_password, verify_password
from app.auth.permissions import PermissionChecker
from app.auth.session import UserContext
from app.database.models import Role, User
from app.schemas.auth import ChangeOwnPasswordRequest, CreateUserRequest, ResetPasswordRequest, UserResponse
from app.services.audit_service import AuditService, EVENT_TYPES

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._audit = AuditService(session)
        self._perms = PermissionChecker(session)

    def list_users(self, actor: UserContext) -> list[UserResponse]:
        if not self._perms.can_manage_users(actor):
            raise PermissionError("Permission denied: create_user")
        users = self._session.scalars(
            select(User)
            .options(joinedload(User.role))
            .where(User.is_bootstrap.is_(False))
            .where(User.is_obsolete.is_(False))
            .order_by(User.id)
        ).all()
        return [
            UserResponse(
                id=u.id,
                username=u.username,
                role_name=u.role.name if u.role else "unknown",
                is_active=u.is_active,
                is_locked=u.is_locked,
            )
            for u in users
        ]

    def create_user(self, actor: UserContext, request: CreateUserRequest) -> UserResponse:
        if not self._perms.can_manage_users(actor):
            raise PermissionError("Permission denied: create_user")

        role = self._session.scalar(select(Role).where(Role.name == request.role_name))
        if role is None:
            raise ValueError(f"Role '{request.role_name}' not found")
        if request.role_name == "bootstrap":
            raise ValueError("Cannot create bootstrap users")

        existing = self._session.scalar(select(User).where(User.username == request.username))
        if existing:
            raise ValueError("Username already exists")

        pw = hash_password(request.password)
        user = User(
            username=request.username,
            password_hash=pw.hash_value,
            password_salt=pw.salt,
            hash_algorithm=pw.algorithm,
            role_id=role.id,
            is_active=True,
            is_obsolete=False,
            created_by=actor.user_id,
        )
        self._session.add(user)
        self._session.flush()
        logger.info(
            "User created: id=%s username=%s role=%s by admin=%s",
            user.id,
            user.username,
            role.name,
            actor.username,
        )

        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["USER_CREATED"],
            description=f"User created: {request.username} ({request.role_name})",
            details={"new_user_id": user.id},
        )

        return UserResponse(
            id=user.id,
            username=user.username,
            role_name=role.name,
            is_active=user.is_active,
            is_locked=user.is_locked,
        )

    def disable_user(self, actor: UserContext, user_id: int) -> None:
        self._perms.require_permission(actor, "disable_user")
        user = self._session.get(User, user_id)
        if user is None:
            raise ValueError("User not found")
        if user.is_bootstrap:
            raise ValueError("Cannot disable bootstrap user")
        if user.id == actor.user_id:
            raise ValueError("Cannot disable your own account")

        user.is_active = False
        user.updated_at = datetime.now(timezone.utc)
        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["USER_DISABLED"],
            description=f"User disabled: {user.username}",
        )

    def enable_user(self, actor: UserContext, user_id: int) -> None:
        self._perms.require_permission(actor, "disable_user")
        user = self._session.get(User, user_id)
        if user is None:
            raise ValueError("User not found")
        if user.is_bootstrap:
            raise ValueError("Cannot modify bootstrap user")

        user.is_active = True
        user.updated_at = datetime.now(timezone.utc)
        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["USER_ENABLED"],
            description=f"User enabled: {user.username}",
        )

    def reset_password(self, actor: UserContext, request: ResetPasswordRequest) -> None:
        self._perms.require_permission(actor, "reset_password")
        user = self._session.get(User, request.user_id)
        if user is None:
            raise ValueError("User not found")
        if user.is_bootstrap:
            raise ValueError("Cannot reset bootstrap user password")

        target_role = user.role.name if user.role else ""
        if not actor.is_bootstrap and actor.role_name == "admin" and target_role != "standard":
            raise ValueError("Administrators can only reset Standard User passwords")

        pw = hash_password(request.new_password)
        if not pw.hash_value:
            raise ValueError("Failed to generate password hash")
        user.password_hash = pw.hash_value.strip()
        user.password_salt = pw.salt
        user.hash_algorithm = pw.algorithm
        user.updated_at = datetime.now(timezone.utc)
        user.failed_login_count = 0
        user.is_locked = False
        user.locked_until = None
        self._session.flush()

        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["PASSWORD_RESET"],
            description=f"Password reset for user: {user.username}",
            details={"target_user_id": user.id},
        )

    def change_own_password(self, actor: UserContext, request: ChangeOwnPasswordRequest) -> None:
        self._perms.require_permission(actor, "change_own_password")
        user = self._session.get(User, actor.user_id)
        if user is None:
            raise ValueError("User not found")

        # Removed current password verification per requirement.

        pw = hash_password(request.new_password)
        if not pw.hash_value:
            raise ValueError("Failed to generate password hash")
        user.password_hash = pw.hash_value.strip()
        user.password_salt = pw.salt
        user.hash_algorithm = pw.algorithm
        user.updated_at = datetime.now(timezone.utc)
        user.failed_login_count = 0
        user.is_locked = False
        user.locked_until = None
        self._session.flush()

        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["PASSWORD_CHANGED"],
            description="Password changed by user",
        )

    def unlock_account(self, actor: UserContext, user_id: int) -> None:
        self._perms.require_permission(actor, "unlock_account")
        user = self._session.get(User, user_id)
        if user is None:
            raise ValueError("User not found")

        user.is_locked = False
        user.failed_login_count = 0
        user.locked_until = None
        user.updated_at = datetime.now(timezone.utc)

        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["USER_ENABLED"],
            description=f"Account unlocked: {user.username}",
        )

    def delete_user(self, actor: UserContext, user_id: int) -> None:
        """Delete a user account without breaking foreign-key-linked history."""
        self._perms.require_permission(actor, "create_user")  # Assuming create_user permission covers deletion
        user = self._session.get(User, user_id)
        if user is None:
            raise ValueError("User not found")
        if user.is_bootstrap:
            raise ValueError("Cannot delete bootstrap user")
        if user.id == actor.user_id:
            raise ValueError("Cannot delete your own account")

        username = user.username
        user.is_active = False
        user.is_obsolete = True
        user.is_locked = True
        user.updated_at = datetime.now(timezone.utc)
        user.username = f"deleted_user_{user.id}"
        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["USER_DELETED"],
            description=f"User deleted: {username}",
        )
