"""Role-based access control and log scoping tests."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.auth.session import get_session_manager
from app.database.models import AuditLog, Base
from app.database.seed import seed_database
from app.schemas.audit import AuditLogFilter
from app.schemas.auth import (
    ChangeOwnPasswordRequest,
    CreateAdminRequest,
    CreateUserRequest,
    LoginRequest,
    ResetPasswordRequest,
)
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.user_service import UserService


def _reset_session():
    sm = get_session_manager()
    sm._session_token = None
    sm._current_user = None
    sm._session_timestamp = None


@pytest.fixture
def db_env(tmp_path: Path):
    _reset_session()
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)

    class _Settings:
        data_dir = tmp_path
        database_filename = "test.db"
        bootstrap_username = "boot"
        bootstrap_password = "Boot@12345"
        max_login_attempts = 5
        lockout_minutes = 15
        session_timeout_minutes = 480

    with patch("app.database.seed.get_settings", return_value=_Settings()), patch(
        "app.services.auth_service.get_settings", return_value=_Settings()
    ):
        session = factory()
        seed_database(session)
        yield factory, _Settings
        session.close()


def _setup_admin(factory):
    session = factory()
    auth = AuthService(session)
    auth.login(LoginRequest(username="boot", password="Boot@12345"))
    auth.create_first_admin(CreateAdminRequest(username="admin1", password="Admin@123"))
    session.commit()
    get_session_manager().logout()
    session.close()

    session = factory()
    auth = AuthService(session)
    auth.login(LoginRequest(username="admin1", password="Admin@123"))
    return session, auth


def test_standard_user_cannot_list_users(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)

    actor = get_session_manager().current_user
    user_svc = UserService(admin_session)
    user_svc.create_user(
        actor,
        CreateUserRequest(username="std1", password="User@1234", role_name="standard"),
    )
    admin_session.commit()
    get_session_manager().logout()
    admin_session.close()

    std_session = factory()
    AuthService(std_session).login(LoginRequest(username="std1", password="User@1234"))
    actor = get_session_manager().current_user

    with pytest.raises(PermissionError):
        UserService(std_session).list_users(actor)


def test_standard_user_sees_only_own_logs(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)

    audit = AuditService(admin_session)
    actor = get_session_manager().current_user
    audit.log(
        user_id=actor.user_id,
        username=actor.username,
        event_type="login",
        description="Admin Logged In",
    )

    user_svc = UserService(admin_session)
    user_svc.create_user(
        actor,
        CreateUserRequest(username="std1", password="User@1234", role_name="standard"),
    )
    admin_session.commit()
    get_session_manager().logout()
    admin_session.close()

    std_session = factory()
    AuthService(std_session).login(LoginRequest(username="std1", password="User@1234"))
    std_actor = get_session_manager().current_user
    AuditService(std_session).log(
        user_id=std_actor.user_id,
        username=std_actor.username,
        event_type="login",
        description="User Logged In",
    )
    std_session.commit()

    logs = AuditService(std_session).query_for_user(std_actor, AuditLogFilter(limit=100))
    assert all(log.username == "std1" for log in logs)
    assert not any(log.username == "admin1" for log in logs)


def test_admin_sees_all_logs(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)
    actor = get_session_manager().current_user

    audit = AuditService(admin_session)
    audit.log(user_id=actor.user_id, username="admin1", event_type="login", description="Admin Logged In")
    audit.log(user_id=None, username="std1", event_type="login", description="User Logged In")
    admin_session.commit()

    logs = AuditService(admin_session).query_for_user(actor, AuditLogFilter(limit=100))
    usernames = {log.username for log in logs}
    assert "admin1" in usernames
    assert "std1" in usernames


def test_change_own_password(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)
    actor = get_session_manager().current_user

    user_svc = UserService(admin_session)
    user_svc.change_own_password(
        actor,
        ChangeOwnPasswordRequest(current_password="Admin@123", new_password="Admin@456"),
    )
    admin_session.commit()
    get_session_manager().logout()

    session = factory()
    auth = AuthService(session)
    assert auth.login(LoginRequest(username="admin1", password="Admin@456")).success


def test_admin_resets_user_password(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)
    actor = get_session_manager().current_user

    user_svc = UserService(admin_session)
    created = user_svc.create_user(
        actor,
        CreateUserRequest(username="std1", password="User@1234", role_name="standard"),
    )
    user_svc.reset_password(
        actor, ResetPasswordRequest(user_id=created.id, new_password="User@9999")
    )
    admin_session.commit()
    get_session_manager().logout()
    admin_session.close()

    session = factory()
    assert AuthService(session).login(
        LoginRequest(username="std1", password="User@9999")
    ).success


def test_admin_cannot_reset_admin_password(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)
    actor = get_session_manager().current_user
    user_svc = UserService(admin_session)

    admin2 = user_svc.create_user(
        actor,
        CreateUserRequest(username="admin2", password="Admin@222", role_name="admin"),
    )
    admin_session.commit()

    with pytest.raises(ValueError, match="Standard User"):
        user_svc.reset_password(
            actor, ResetPasswordRequest(user_id=admin2.id, new_password="Admin@999")
        )


def test_bootstrap_resets_admin_password(db_env):
    factory, settings = db_env
    admin_session, _ = _setup_admin(factory)
    actor = get_session_manager().current_user
    user_svc = UserService(admin_session)

    admin2 = user_svc.create_user(
        actor,
        CreateUserRequest(username="admin2", password="Admin@222", role_name="admin"),
    )
    admin_session.commit()
    get_session_manager().logout()
    admin_session.close()

    boot_session = factory()
    AuthService(boot_session).login(
        LoginRequest(username=settings.bootstrap_username, password=settings.bootstrap_password)
    )
    boot_actor = get_session_manager().current_user
    user_svc = UserService(boot_session)
    user_svc.reset_password(
        boot_actor, ResetPasswordRequest(user_id=admin2.id, new_password="Admin@888")
    )
    boot_session.commit()
    get_session_manager().logout()
    boot_session.close()

    session = factory()
    assert AuthService(session).login(
        LoginRequest(username="admin2", password="Admin@888")
    ).success


def test_standard_cannot_reset_other_password(db_env):
    factory, _ = db_env
    admin_session, _ = _setup_admin(factory)
    actor = get_session_manager().current_user
    user_svc = UserService(admin_session)
    user_svc.create_user(
        actor,
        CreateUserRequest(username="std1", password="User@1234", role_name="standard"),
    )
    user_svc.create_user(
        actor,
        CreateUserRequest(username="std2", password="User@5678", role_name="standard"),
    )
    admin_session.commit()
    get_session_manager().logout()
    admin_session.close()

    session = factory()
    AuthService(session).login(LoginRequest(username="std1", password="User@1234"))
    actor = get_session_manager().current_user

    with pytest.raises(PermissionError):
        user_svc = UserService(session)
        user_svc.reset_password(
            actor, ResetPasswordRequest(user_id=999, new_password="User@9999")
        )
