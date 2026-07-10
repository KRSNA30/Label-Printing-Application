"""In-memory session management."""

from __future__ import annotations

import gc
import logging
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from config.settings import get_settings

logger = logging.getLogger(__name__)

AuthStateCallback = Callable[[bool], None]


@dataclass
class UserContext:
    user_id: int
    username: str
    role_name: str
    permissions: list[str] = field(default_factory=list)
    is_bootstrap: bool = False
    is_obsolete: bool = False


class SessionManager:
    """Singleton in-memory session store."""

    _instance: SessionManager | None = None

    def __new__(cls) -> SessionManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self._session_token: str | None = None
        self._current_user: UserContext | None = None
        self._session_timestamp: datetime | None = None
        self._validation_cache: dict[str, Any] = {}
        self._auth_cache: dict[str, Any] = {}
        self._state_listeners: list[AuthStateCallback] = []
        self._initialized = True

    @property
    def session_token(self) -> str | None:
        return self._session_token

    @property
    def current_user(self) -> UserContext | None:
        if not self.is_authenticated():
            return None
        return self._current_user

    def is_authenticated(self) -> bool:
        if self._session_token is None or self._current_user is None:
            return False
        if self._is_expired():
            self._clear_session(notify=False)
            return False
        return True

    def add_state_listener(self, callback: AuthStateCallback) -> None:
        if callback not in self._state_listeners:
            self._state_listeners.append(callback)

    def remove_state_listener(self, callback: AuthStateCallback) -> None:
        if callback in self._state_listeners:
            self._state_listeners.remove(callback)

    def _notify_state_change(self, authenticated: bool) -> None:
        for listener in list(self._state_listeners):
            try:
                listener(authenticated)
            except Exception as exc:
                logger.error("Auth state listener error: %s", exc)

    def _is_expired(self) -> bool:
        if self._session_timestamp is None:
            return True
        settings = get_settings()
        expiry = self._session_timestamp + timedelta(minutes=settings.session_timeout_minutes)
        return datetime.now(timezone.utc) > expiry

    def login(self, user: UserContext) -> str:
        """Create an authenticated session for the given user."""
        token = secrets.token_urlsafe(32)
        self._session_token = token
        self._current_user = user
        self._session_timestamp = datetime.now(timezone.utc)
        self._validation_cache.clear()
        self._auth_cache.clear()
        logger.info("Session created for user '%s' (role=%s)", user.username, user.role_name)
        self._notify_state_change(True)
        return token

    def create_session(self, user: UserContext) -> str:
        """Alias for login() — used by AuthService."""
        return self.login(user)

    def logout(self) -> bool:
        if self._session_token is None and self._current_user is None:
            logger.debug("Logout called with no active session — no-op")
            return False
        username = self._current_user.username if self._current_user else "unknown"
        self._clear_session(notify=True)
        logger.info("Session cleared for user '%s'", username)
        return True

    def _clear_session(self, *, notify: bool) -> None:
        self._session_token = None
        self._current_user = None
        self._session_timestamp = None
        self._validation_cache.clear()
        self._auth_cache.clear()
        gc.collect()
        if notify:
            self._notify_state_change(False)

    def get_validation_cache(self) -> dict[str, Any]:
        return self._validation_cache

    def set_validation_cache(self, key: str, value: Any) -> None:
        self._validation_cache[key] = value

    def clear_validation_cache(self) -> None:
        self._validation_cache.clear()


def get_session_manager() -> SessionManager:
    return SessionManager()
