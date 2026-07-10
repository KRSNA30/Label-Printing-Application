"""Database engine, session factory, and initialization."""

from __future__ import annotations

import logging
import os
import stat
from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.models import Base
from config.settings import get_settings

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionFactory: sessionmaker[Session] | None = None


def _sqlite_connect_args() -> dict:
    return {"check_same_thread": False}


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        settings = get_settings()
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{settings.database_path.as_posix()}"
        _engine = create_engine(
            db_url,
            connect_args=_sqlite_connect_args(),
            echo=False,
            pool_pre_ping=True,
        )

        @event.listens_for(_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(bind=get_engine(), autocommit=False, autoflush=False)
    return _SessionFactory


@contextmanager
def get_db() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _harden_database_permissions(db_path: str) -> None:
    """Apply best-effort restrictive permissions on the database file."""
    try:
        os.chmod(db_path, stat.S_IRUSR | stat.S_IWUSR)
        logger.info("Applied restrictive permissions (0o600) to database: %s", db_path)
    except OSError as exc:
        logger.warning(
            "Could not set restrictive permissions on %s: %s. "
            "On Windows, consider: icacls application.db /inheritance:r /grant:r \"%%USERNAME%%:F\"",
            db_path,
            exc,
        )


def init_database() -> None:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db_path = settings.database_path
    is_new = not db_path.exists()

    engine = get_engine()
    Base.metadata.create_all(bind=engine)

    if is_new:
        _harden_database_permissions(str(db_path))

    from app.database.seed import seed_database

    with get_db() as session:
        seed_database(session)

    logger.info("Database initialized at %s", settings.database_path)
