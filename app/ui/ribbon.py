"""Ribbon menu bar with authentication and role-aware button visibility."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QMenu, QPushButton, QToolButton, QWidget


class RibbonBar(QWidget):
    login_clicked = pyqtSignal()
    logout_clicked = pyqtSignal()
    validate_clicked = pyqtSignal()
    users_clicked = pyqtSignal()
    logs_clicked = pyqtSignal()
    about_clicked = pyqtSignal()
    change_password_clicked = pyqtSignal()
    _WORKFLOW_KEYS = ("validate", "logs")

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ribbonBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        self._buttons: dict[str, QPushButton] = {}

        specs = [
            ("auth", "Login", self._on_auth_clicked, True),
            ("validate", "Validate", self.validate_clicked, False),
            ("users", "Users", self.users_clicked, False),
            ("logs", "Logs", self.logs_clicked, False),
            ("about", "About", self.about_clicked, False),
        ]

        for key, text, signal, is_primary in specs:
            btn = QPushButton(text)
            if is_primary:
                btn.setProperty("primary", True)

            if key == "auth":
                btn.clicked.connect(signal)
            else:
                btn.clicked.connect(signal.emit)

            self._buttons[key] = btn
            layout.addWidget(btn)

        self._password_btn = self._build_password_button()
        layout.addWidget(self._password_btn)

        layout.addStretch()
        self._authenticated = False
        self.set_authenticated(False)

    def _build_password_button(self) -> QToolButton:
        btn = QToolButton(self)
        btn.setText("\u2699")
        btn.setToolTip("Password Settings")
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedSize(40, 40)
        btn.setStyleSheet("""
            QToolButton {
                color: #475569;
                font-size: 20pt;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                background: #f8fafc;
                padding: 2px;
            }
            QToolButton:hover {
                color: #1e40af;
                background: #eff6ff;
                border-color: #bfdbfe;
            }
            QToolButton::menu-indicator {
                image: none;
            }
        """)

        menu = QMenu(btn)
        change_action = menu.addAction("Change My Password")
        change_action.triggered.connect(self.change_password_clicked.emit)
        btn.setMenu(menu)
        return btn

    def _on_auth_clicked(self) -> None:
        if self._authenticated:
            self.logout_clicked.emit()
        else:
            self.login_clicked.emit()

    def set_authenticated(self, authenticated: bool) -> None:
        self._authenticated = authenticated
        self._buttons["auth"].setText("Logout" if authenticated else "Login")

        for key in self._WORKFLOW_KEYS:
            self._buttons[key].setEnabled(authenticated)
        if not authenticated:
            self._buttons["users"].setVisible(False)
            self._buttons["logs"].setVisible(False)
            self._password_btn.setVisible(False)

    def set_role_access(self, role_name: str, permissions: list[str]) -> None:
        is_admin = role_name == "admin"
        is_bootstrap = role_name == "bootstrap"
        is_standard = role_name == "standard"
        can_logs = (
            "view_logs" in permissions
            or "view_own_logs" in permissions
            or is_bootstrap
        )
        can_manage_users = is_bootstrap or (is_admin and "create_user" in permissions)
        can_password_menu = is_bootstrap or (
            "change_own_password" in permissions or "reset_password" in permissions
        )
        can_ribbon_password = is_standard and "change_own_password" in permissions

        self._buttons["users"].setVisible(can_manage_users)# no visibility of "Users" button for standard users
        self._buttons["logs"].setVisible(can_logs)
        self._password_btn.setVisible(can_ribbon_password)

        for key in self._WORKFLOW_KEYS:
            if key == "logs" and not can_logs:
                continue
            self._buttons[key].setEnabled(True)

        self._buttons["users"].setEnabled(can_manage_users or can_password_menu)
        self._password_btn.setEnabled(can_ribbon_password)
