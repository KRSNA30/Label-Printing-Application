"""Single-PC upload validation tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.models import Base, Role, Upload, User
from app.services.validation_service import ValidationService


@pytest.fixture
def db_session(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    role = Role(name="admin", description="Administrator")
    user = User(
        username="Admin",
        password_hash="test",
        password_salt="test",
        hash_algorithm="argon2",
        role=role,
        is_active=True,
    )
    session.add_all([role, user])
    session.commit()
    yield session
    session.close()


def test_validate_single_pc_column_accepts_15_and_16_character_values(
    db_session: Session, tmp_path: Path
):
    file_path = tmp_path / "labels.xlsx"
    pd.DataFrame({"PC": ["ABCDE-1234-WXYZ", "ABCDEF-1234-WXYZ"]}).to_excel(
        file_path, index=False
    )
    upload = Upload(
        user_id=1,
        filename=file_path.name,
        file_path=str(file_path),
        file_type="xlsx",
        validation_status="pending",
    )
    db_session.add(upload)
    db_session.commit()

    actor = type(
        "Actor",
        (),
        {"user_id": 1, "username": "Admin", "role_name": "admin", "permissions": []},
    )()
    summary = ValidationService(db_session).validate_upload(actor, upload.id)

    assert summary.status == "passed"
    assert summary.passed_rows == 2
    assert summary.failed_rows == 0
