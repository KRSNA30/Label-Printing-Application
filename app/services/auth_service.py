"""Authentication service."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.auth.bootstrap import disable_bootstrap_user, is_bootstrap_disabled
from app.auth.password import hash_password, login_audit_message, verify_password
from app.auth.permissions import PermissionChecker
from app.auth.session import get_session_manager
from app.database.models import LoginHistory, Role, SystemSetting, User
from app.schemas.auth import CreateAdminRequest, LoginRequest, LoginResponse
from app.services.audit_service import AuditService, EVENT_TYPES
from config.settings import get_settings

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._audit = AuditService(session)
        self._perms = PermissionChecker(session)
        self._settings = get_settings()

    def login(self, request: LoginRequest) -> LoginResponse:
        logger.info("Login attempt for username='%s'", request.username)

        user = self._session.scalar(
            select(User)
            .options(joinedload(User.role))
            .where(User.username == request.username)
        )

        if user is None:
            total_users = self._session.scalar(select(func.count()).select_from(User)) or 0
            logger.warning(
                "Login failed: user '%s' not found (total users in database: %s)",
                request.username,
                total_users,
            )
            self._record_login(None, request.username, False, "User not found")
            self._audit.log(
                user_id=None,
                username=request.username,
                event_type=EVENT_TYPES["FAILED_LOGIN"],
                description="Login failed: user not found",
                success=False,
            )
            return LoginResponse(success=False, message="Invalid username or password")

        logger.debug(
            "User found: id=%s role=%s bootstrap=%s active=%s",
            user.id,
            user.role.name if user.role else None,
            user.is_bootstrap,
            user.is_active,
        )

        if user.is_obsolete or not user.is_active:
            logger.warning("Login failed: account '%s' is disabled or obsolete", request.username)
            self._record_login(user.id, request.username, False, "Account disabled")
            return LoginResponse(success=False, message="Account is disabled")

        # Bootstrap user is now permanently available.
        if user.is_bootstrap:
             logger.debug("Bootstrap account login")

        if user.is_locked and user.locked_until:
            if datetime.now(timezone.utc) < user.locked_until:
                logger.warning("Login failed: account '%s' is locked", request.username)
                return LoginResponse(
                    success=False,
                    message=f"Account locked until {user.locked_until.isoformat()}",
                )
            user.is_locked = False
            user.failed_login_count = 0
            user.locked_until = None

        if not verify_password(
            request.password, user.password_hash, user.hash_algorithm, user.password_salt
        ):
            user.failed_login_count += 1
            if user.failed_login_count >= self._settings.max_login_attempts:
                user.is_locked = True
                user.locked_until = datetime.now(timezone.utc) + timedelta(
                    minutes=self._settings.lockout_minutes
                )
                logger.warning("Account '%s' locked after failed attempts", request.username)
            self._session.flush()
            self._record_login(user.id, request.username, False, "Invalid password")
            self._audit.log(
                user_id=user.id,
                username=request.username,
                event_type=EVENT_TYPES["FAILED_LOGIN"],
                description="Login failed: invalid password",
                success=False,
            )
            logger.warning("Login failed: invalid password for '%s'", request.username)
            return LoginResponse(success=False, message="Invalid username or password")

        user.failed_login_count = 0
        user.is_locked = False
        user.locked_until = None
        self._session.flush()

        ctx = self._perms.build_user_context(user)
        token = get_session_manager().login(ctx)

        self._record_login(user.id, request.username, True)
        role_name = user.role.name if user.role else "unknown"
        audit_desc = login_audit_message(role_name)
        self._audit.log(
            user_id=user.id,
            username=request.username,
            event_type=EVENT_TYPES["LOGIN"],
            description=audit_desc,
            details={"role": role_name},
        )

        requires_setup = user.is_bootstrap and not is_bootstrap_disabled(self._session)
        logger.info(
            "Login successful for '%s' — %s (requires_setup=%s)",
            user.username,
            audit_desc,
            requires_setup,
        )

        return LoginResponse(
            success=True,
            message="Login successful",
            token=token,
            username=user.username,
            role=user.role.name if user.role else None,
            requires_setup=requires_setup,
            permissions=ctx.permissions,
        )

    def logout(self) -> bool:
        sm = get_session_manager()
        if not sm.is_authenticated():
            logger.info("Logout requested but no active session")
            return False

        user = sm.current_user
        if user:
            self._audit.log(
                user_id=user.user_id,
                username=user.username,
                event_type=EVENT_TYPES["LOGOUT"],
                description="User logged out",
            )
            logger.info("Logout for user '%s'", user.username)
        sm.logout()
        return True

    def create_first_admin(self, request: CreateAdminRequest) -> LoginResponse:
        sm = get_session_manager()
        current = sm.current_user
        if current is None or not current.is_bootstrap:
            return LoginResponse(success=False, message="Only bootstrap user can create first admin")

        admin_role = self._session.scalar(select(Role).where(Role.name == "admin"))
        if admin_role is None:
            return LoginResponse(success=False, message="Admin role not found")

        existing = self._session.scalar(select(User).where(User.username == request.username))
        if existing:
            return LoginResponse(success=False, message="Username already exists")

        pw = hash_password(request.password)
        admin = User(
            username=request.username,
            password_hash=pw.hash_value,
            password_salt=pw.salt,
            hash_algorithm=pw.algorithm,
            role_id=admin_role.id,
            is_active=True,
            is_obsolete=False,
            created_by=current.user_id,
        )
        self._session.add(admin)
        self._session.flush()

        # Update setting but DO NOT disable bootstrap user
        setting = self._session.scalar(select(SystemSetting).where(SystemSetting.key == "first_admin_created"))
        if setting:
            setting.value = "true"
            setting.updated_at = datetime.now(timezone.utc)

        self._audit.log(
            user_id=current.user_id,
            username=current.username,
            event_type=EVENT_TYPES["USER_CREATED"],
            description=f"First admin created: {request.username}",
            details={"new_user_id": admin.id, "role": "admin"},
        )

        return LoginResponse(
            success=True,
            message=f"Administrator '{request.username}' successfully created.",
        )


    def _record_login(
        self, user_id: int | None, username: str, success: bool, reason: str = ""
    ) -> None:
        entry = LoginHistory(
            user_id=user_id,
            username=username,
            success=success,
            ip_address="127.0.0.1",
            failure_reason=reason if not success else None,
        )
        self._session.add(entry)
