"""Settings dialog with Security section."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.ui.api_client import ApiClient
from app.ui.auth_controller import AuthController
from app.ui.dialogs.password_dialogs import ChangePasswordDialog, ResetUserPasswordDialog


class SettingsDialog(QDialog):
    def __init__(self, api: ApiClient, auth: AuthController, parent=None) -> None:
        super().__init__(parent)
        self._api = api
        self._auth = auth
        self.setWindowTitle("Settings")
        self.setMinimumSize(320, 220)
        self.resize(360, 260)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("Settings")
        title.setStyleSheet("font-size: 14pt; font-weight: bold;")
        layout.addWidget(title)

        security_group = QGroupBox("Security")
        security_layout = QVBoxLayout(security_group)
        security_layout.setSpacing(8)

        change_pw_btn = QPushButton("Change My Password")
        change_pw_btn.setProperty("primary", True)
        change_pw_btn.clicked.connect(self._change_password)
        security_layout.addWidget(change_pw_btn)

        self.reset_pw_btn = QPushButton("Reset User Password")
        self.reset_pw_btn.clicked.connect(self._reset_user_password)
        is_admin = self._auth.has_permission("reset_password")
        self.reset_pw_btn.setVisible(is_admin)
        security_layout.addWidget(self.reset_pw_btn)

        layout.addWidget(security_group)
        layout.addStretch()

    def _change_password(self) -> None:
        dlg = ChangePasswordDialog(self)
        if dlg.exec():
            current, new_pw = dlg.get_passwords()
            try:
                result = self._api.change_own_password(current, new_pw)
                if result.get("success"):
                    QMessageBox.information(self, "Success", "Your password has been changed.")
                else:
                    QMessageBox.warning(
                        self, "Error", result.get("message", "Could not change password.")
                    )
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def _reset_user_password(self) -> None:
        if not self._auth.has_permission("reset_password"):
            QMessageBox.warning(self, "Access Denied", "You do not have permission for this action.")
            return
        dlg = ResetUserPasswordDialog(self._api, self)
        dlg.exec()
