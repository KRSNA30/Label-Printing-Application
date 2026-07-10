"""Tests for bootstrap user ensure/sync."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.password import verify_password
from app.database.models import Base, User
from app.database.seed import ensure_bootstrap_user, seed_database


@pytest.fixture
def db_session(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


def test_ensure_bootstrap_creates_placeholder_when_credentials_blank(db_session: Session):
    seed_database(db_session)
    user = db_session.scalar(select(User).where(User.is_bootstrap.is_(True)))
    assert user is not None
    assert user.username == "__bootstrap__"


def test_ensure_bootstrap_syncs_credentials_from_settings(db_session: Session):
    seed_database(db_session)

    with patch("app.database.seed.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.bootstrap_username = "Devil"
        settings.bootstrap_password = "Password@123"
        user = ensure_bootstrap_user(db_session)
        db_session.commit()

    assert user is not None
    assert user.username == "Devil"
    assert verify_password(
        "Password@123", user.password_hash, user.hash_algorithm, user.password_salt
    )


def test_login_finds_synced_bootstrap_user(db_session: Session):
    from app.services.auth_service import AuthService
    from app.schemas.auth import LoginRequest

    seed_database(db_session)
    with patch("app.database.seed.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.bootstrap_username = "Devil"
        settings.bootstrap_password = "Password@123"
        ensure_bootstrap_user(db_session)
        db_session.commit()

    auth = AuthService(db_session)
    result = auth.login(LoginRequest(username="Devil", password="Password@123"))
    assert result.success is True
    assert result.username == "Devil"
