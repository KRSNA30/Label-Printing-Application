"""Centralized authentication controller for the UI layer."""

from __future__ import annotations

import logging
from typing import Any

from PyQt6.QtCore import QObject, pyqtSignal

from app.auth.session import UserContext, get_session_manager
from app.ui.direct_service import LocalService

logger = logging.getLogger(__name__)

LOGIN_REQUIRED_MESSAGE = "Please log in first."


class AuthController(QObject):
    """Bridges API login/logout with in-memory session and UI state."""

    auth_state_changed = pyqtSignal(bool)
    user_changed = pyqtSignal(object)

    def __init__(self, api: LocalService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._api = api
        self._session = get_session_manager()
        self._session.add_state_listener(self._on_session_state_changed)

    def is_authenticated(self) -> bool:
        return self._session.is_authenticated()

    def current_user(self) -> UserContext | None:
        return self._session.current_user

    def login(self, username: str, password: str) -> dict[str, Any]:
        logger.info("UI login request for username='%s'", username)
        result = self._api.login(username, password)
        if result.get("success"):
            user = self._session.current_user
            logger.info("UI login succeeded for '%s'", user.username if user else username)
            self.auth_state_changed.emit(True)
            self.user_changed.emit(user)
        else:
            logger.warning("UI login failed: %s", result.get("message"))
        return result

    def logout(self) -> bool:
        if not self.is_authenticated():
            logger.info("UI logout blocked — no active session")
            return False
        try:
            self._api.logout()
        except Exception as exc:
            logger.warning("API logout call failed: %s — clearing local session", exc)
        self._session.logout()
        self.auth_state_changed.emit(False)
        self.user_changed.emit(None)
        return True

    def setup_admin(self, username: str, password: str) -> dict[str, Any]:
        result = self._api.setup_admin(username, password)
        if result.get("success"):
            self.logout()
        return result

    def has_permission(self, permission: str) -> bool:
        user = self.current_user()
        if user is None:
            return False
        if user.is_bootstrap:
            return True
        return permission in user.permissions

    def _on_session_state_changed(self, authenticated: bool) -> None:
        self.auth_state_changed.emit(authenticated)
        self.user_changed.emit(self._session.current_user if authenticated else None)
