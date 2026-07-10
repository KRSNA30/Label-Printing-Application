"""End-to-end authentication and user management tests."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.auth.password import login_audit_message, validate_password_strength
from app.database.models import AuditLog, Base, User
from app.database.seed import seed_database
from app.schemas.auth import CreateAdminRequest, CreateUserRequest, LoginRequest
from app.auth.session import get_session_manager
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


@pytest.mark.parametrize(
    "password",
    ["123", "password", "admin123", "ABC123"],
)
def test_weak_passwords_rejected(password: str):
    valid, _ = validate_password_strength(password)
    assert valid is False


def test_strong_password_accepted():
    valid, _ = validate_password_strength("Admin@123")
    assert valid is True


def test_login_audit_messages():
    assert login_audit_message("admin") == "Admin Logged In"
    assert login_audit_message("standard") == "User Logged In"


def test_admin_creates_standard_user_and_login(db_env):
    factory, _ = db_env
    session = factory()

    auth = AuthService(session)
    assert auth.login(LoginRequest(username="boot", password="Boot@12345")).success

    result = auth.create_first_admin(
        CreateAdminRequest(username="admin1", password="Admin@123")
    )
    assert result.success is True
    session.commit()

    session2 = factory()
    auth2 = AuthService(session2)
    login_admin = auth2.login(LoginRequest(username="admin1", password="Admin@123"))
    assert login_admin.success is True

    audit = session2.scalars(
        select(AuditLog).where(AuditLog.event_type == "login").order_by(AuditLog.id.desc())
    ).first()
    assert audit is not None
    assert audit.event_description == "Admin Logged In"

    actor = get_session_manager().current_user
    user_svc = UserService(session2)
    created = user_svc.create_user(
        actor,
        CreateUserRequest(username="stduser", password="User@1234", role_name="standard"),
    )
    session2.commit()
    assert created.role_name == "standard"

    get_session_manager().logout()

    session3 = factory()
    auth3 = AuthService(session3)
    login_std = auth3.login(LoginRequest(username="stduser", password="User@1234"))
    assert login_std.success is True
    assert login_std.role == "standard"

    std_audit = session3.scalars(
        select(AuditLog).where(
            AuditLog.username == "stduser", AuditLog.event_type == "login"
        )
    ).first()
    assert std_audit is not None
    assert std_audit.event_description == "User Logged In"

    db_user = session3.scalar(select(User).where(User.username == "stduser"))
    assert db_user is not None
    assert db_user.is_active is True


def test_weak_admin_password_rejected_by_api_schema():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        CreateAdminRequest(username="admin", password="123")
