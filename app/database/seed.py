"""Seed roles, permissions, and bootstrap user."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.bootstrap import is_bootstrap_disabled
from app.auth.password import hash_password
from app.database.models import Permission, Role, RolePermission, SystemSetting, User
from config.settings import get_settings

logger = logging.getLogger(__name__)

ROLES = [
    ("bootstrap", "Initial setup user — disabled after first admin"),
    ("admin", "Full system access"),
    ("standard", "Upload, validate, and print"),
]

PERMISSIONS = [
    ("login", "Login to application"),
    ("setup_admin", "Create first admin during bootstrap"),
    ("view_setup", "View setup screen"),
    ("create_user", "Create users"),
    ("disable_user", "Disable users"),
    ("reset_password", "Reset user passwords"),
    ("unlock_account", "Unlock locked accounts"),
    ("upload_file", "Upload Excel/CSV files"),
    ("validate_file", "Validate uploaded files"),
    ("print_labels", "Print labels"),
    ("view_own_print_jobs", "View own print jobs"),
    ("view_logs", "View audit logs"),
    ("view_login_history", "View login history"),
    ("view_print_history", "View print history"),
    ("view_uploads", "View uploaded files"),
    ("view_validation_failures", "View validation failures"),
    ("export_reports", "Export reports"),
    ("view_settings", "View and modify settings"),
    ("view_own_logs", "View own activity logs"),
    ("change_own_password", "Change own password"),
]

ROLE_PERMISSION_MAP: dict[str, list[str]] = {
    "bootstrap": [p[0] for p in PERMISSIONS],
    "admin": [p[0] for p in PERMISSIONS],
    "standard": [
        "login",
        "upload_file",
        "validate_file",
        "print_labels",
        "view_own_print_jobs",
        "view_own_logs",
        "change_own_password",
        "view_settings",
    ],
}


def seed_database(session: Session) -> None:
    _seed_roles_and_permissions(session)
    ensure_bootstrap_user(session)
    _seed_system_settings(session)
    session.commit()
    _log_startup_users(session)


def _seed_roles_and_permissions(session: Session) -> None:
    role_map: dict[str, Role] = {}
    for name, desc in ROLES:
        existing = session.scalar(select(Role).where(Role.name == name))
        if existing:
            role_map[name] = existing
        else:
            role = Role(name=name, description=desc)
            session.add(role)
            session.flush()
            role_map[name] = role
            logger.info("Created role: %s", name)

    perm_map: dict[str, Permission] = {}
    for code, desc in PERMISSIONS:
        existing = session.scalar(select(Permission).where(Permission.code == code))
        if existing:
            perm_map[code] = existing
        else:
            perm = Permission(code=code, description=desc)
            session.add(perm)
            session.flush()
            perm_map[code] = perm

    for role_name, perm_codes in ROLE_PERMISSION_MAP.items():
        role = role_map[role_name]
        for code in perm_codes:
            exists = session.scalar(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == perm_map[code].id,
                )
            )
            if not exists:
                session.add(RolePermission(role_id=role.id, permission_id=perm_map[code].id))


def ensure_bootstrap_user(session: Session) -> User | None:
    """Create or sync the bootstrap user from settings on every startup."""
    if is_bootstrap_disabled(session):
        logger.info("Bootstrap account disabled — skipping bootstrap user ensure")
        return None

    settings = get_settings()
    bootstrap_role = session.scalar(select(Role).where(Role.name == "bootstrap"))
    if bootstrap_role is None:
        logger.error("Bootstrap role not found — cannot ensure bootstrap user")
        return None

    username = settings.bootstrap_username.strip()
    password = settings.bootstrap_password.strip()
    bootstrap = session.scalar(select(User).where(User.is_bootstrap.is_(True)))

    if not username or not password:
        if bootstrap is None:
            pw = hash_password("__UNSET_BOOTSTRAP__")
            bootstrap = User(
                username="__bootstrap__",
                password_hash=pw.hash_value,
                password_salt=pw.salt,
                hash_algorithm=pw.algorithm,
                role_id=bootstrap_role.id,
                is_active=True,
                is_bootstrap=True,
                is_obsolete=False,
            )
            session.add(bootstrap)
            session.flush()
            logger.warning(
                "Bootstrap user created as '__bootstrap__' — credentials blank in "
                "config/settings.py. Set bootstrap_username and bootstrap_password, "
                "then restart the application to sync."
            )
        else:
            logger.info(
                "Bootstrap user exists (username=%s); settings credentials are blank",
                bootstrap.username,
            )
        return bootstrap

    # Credentials configured — create or sync
    pw = hash_password(password)
    if bootstrap is None:
        conflict = session.scalar(select(User).where(User.username == username))
        if conflict:
            logger.error(
                "Cannot create bootstrap user '%s': username already taken by user id=%s",
                username,
                conflict.id,
            )
            return None
        bootstrap = User(
            username=username,
            password_hash=pw.hash_value,
            password_salt=pw.salt,
            hash_algorithm=pw.algorithm,
            role_id=bootstrap_role.id,
            is_active=True,
            is_bootstrap=True,
            is_obsolete=False,
        )
        session.add(bootstrap)
        session.flush()
        logger.info("Bootstrap user created from settings (username=%s)", username)
        return bootstrap

    # Update existing bootstrap user to match settings
    if bootstrap.username != username:
        conflict = session.scalar(
            select(User).where(User.username == username, User.id != bootstrap.id)
        )
        if conflict:
            logger.error(
                "Cannot rename bootstrap to '%s': username already taken", username
            )
        else:
            logger.info(
                "Bootstrap username updated: %s -> %s", bootstrap.username, username
            )
            bootstrap.username = username

    bootstrap.password_hash = pw.hash_value
    bootstrap.password_salt = pw.salt
    bootstrap.hash_algorithm = pw.algorithm
    bootstrap.is_active = True
    bootstrap.is_obsolete = False
    bootstrap.updated_at = datetime.now(timezone.utc)
    session.flush()
    logger.info("Bootstrap user credentials synced from settings (username=%s)", username)
    return bootstrap


def _seed_system_settings(session: Session) -> None:
    defaults = [
        ("bootstrap_disabled", "false", "Whether bootstrap account has been disabled"),
        ("first_admin_created", "false", "Whether first admin has been created"),
    ]
    for key, value, desc in defaults:
        if not session.scalar(select(SystemSetting).where(SystemSetting.key == key)):
            session.add(SystemSetting(key=key, value=value, description=desc))


def _log_startup_users(session: Session) -> None:
    users = session.scalars(select(User)).all()
    logger.info("Database contains %d user(s) after startup seed:", len(users))
    for u in users:
        logger.info(
            "  id=%s username=%s role_id=%s bootstrap=%s active=%s obsolete=%s",
            u.id,
            u.username,
            u.role_id,
            u.is_bootstrap,
            u.is_active,
            u.is_obsolete,
        )
