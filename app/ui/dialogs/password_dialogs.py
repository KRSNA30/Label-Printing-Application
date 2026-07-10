"""Password change dialogs."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMessageBox,
)

from app.auth.password import validate_password_strength
from app.ui.direct_service import LocalService
from app.ui.widgets.password_field import PasswordField


class ChangePasswordDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Change Password")
        self.setMinimumWidth(360)

        layout = QFormLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.new_field = PasswordField("New password")

        layout.addRow("New Password:", self.new_field)

        hint = QLabel("8+ chars with upper, lower, number, and symbol.")
        hint.setWordWrap(True)
        layout.addRow(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _validate(self) -> None:
        new_pw = self.new_field.text().strip()

        valid, error = validate_password_strength(new_pw)
        if not valid:
            QMessageBox.warning(self, "Weak Password", error)
            return

        self.accept()

    def get_passwords(self) -> tuple[str, str]:
        return "", self.new_field.text().strip()


class ResetUserPasswordDialog(QDialog):
    def __init__(self, api: LocalService, parent=None) -> None:
        super().__init__(parent)
        self._api = api
        self.setWindowTitle("Reset User Password")
        self.setMinimumWidth(360)

        layout = QFormLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        self.user_combo = QComboBox()
        self.password_field = PasswordField("New password")
        self.confirm_field = PasswordField("Confirm password")

        layout.addRow("User:", self.user_combo)
        layout.addRow("New Password:", self.password_field)
        layout.addRow("Confirm:", self.confirm_field)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_reset)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self._load_users()

    def _load_users(self) -> None:
        try:
            users = self._api.list_users()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        me = self._api.me()
        is_bootstrap = me.get("is_bootstrap", False)
        actor_role = me.get("role", "")

        self.user_combo.clear()
        for u in users:
            role = u.get("role_name", "").lower()
            if is_bootstrap:
                if role not in ("standard", "admin"):
                    continue
            elif actor_role == "admin":
                if role != "standard":
                    continue
            else:
                continue

            role_label = "Administrator" if role == "admin" else "Standard User"
            label = f"{u.get('username')} ({role_label})"
            self.user_combo.addItem(label, u.get("id"))

    def _validate_and_reset(self) -> None:
        if self.user_combo.count() == 0:
            QMessageBox.warning(self, "Validation", "No users available.")
            return

        pw = self.password_field.text().strip()
        confirm = self.confirm_field.text().strip()
        valid, error = validate_password_strength(pw)
        if not valid:
            QMessageBox.warning(self, "Weak Password", error)
            return
        if pw != confirm:
            QMessageBox.warning(self, "Validation", "Passwords do not match.")
            return

        user_id = self.user_combo.currentData()
        try:
            self._api.reset_user_password(int(user_id), pw)
            QMessageBox.information(self, "Success", "Password reset successfully.")
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
