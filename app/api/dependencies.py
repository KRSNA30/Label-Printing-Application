"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.session import UserContext, get_session_manager
from app.database.engine import get_session_factory


def get_db_session() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_current_user() -> UserContext:
    sm = get_session_manager()
    user = sm.current_user
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login First")
    return user


def require_permission(permission: str):
    def _checker(user: UserContext = Depends(get_current_user)) -> UserContext:
        if permission not in user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied"
            )
        return user

    return _checker


def require_any_permission(*permissions: str):
    def _checker(user: UserContext = Depends(get_current_user)) -> UserContext:
        if not any(p in user.permissions for p in permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied"
            )
        return user

    return _checker
