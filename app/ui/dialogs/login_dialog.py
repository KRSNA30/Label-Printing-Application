"""Login and setup dialogs."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from app.auth.password import validate_password_strength
from app.ui.widgets.password_field import PasswordField

LOGIN_REQUIRED_MESSAGE = "Please log in first."


class LoginDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Login")
        self.setMinimumWidth(400)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        form = QFormLayout()
        form.setSpacing(8)

        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("Username")
        self.password_field = PasswordField("Password")

        form.addRow("Username:", self.username_edit)
        form.addRow("Password:", self.password_field)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn:
            ok_btn.setProperty("primary", True)
            ok_btn.setText("Log In")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_credentials(self) -> tuple[str, str]:
        return (
            self.username_edit.text().strip(),
            self.password_field.text().strip(),
        )


class SetupAdminDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create First Admin")
        self.setMinimumWidth(440)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)

        layout.addWidget(QLabel("Create the first administrator account."))
        layout.addWidget(QLabel("Use the credentials to log back in"))

        form = QFormLayout()
        self.username_edit = QLineEdit()
        self.password_field = PasswordField("Password")
        self.confirm_field = PasswordField("Confirm Password")

        form.addRow("Admin Username:", self.username_edit)
        form.addRow("Password:", self.password_field)
        form.addRow("Confirm Password:", self.confirm_field)
        layout.addLayout(form)

        hint = QLabel(
            "Password must be at least 8 characters and include uppercase, "
            "lowercase, a number, and a special character.\n"
            "Example: Admin@123"
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate_and_accept(self) -> None:
        username = self.username_edit.text().strip()
        if not username:
            QMessageBox.warning(self, "Validation", "Username is required.")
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

        self.accept()

    def get_credentials(self) -> tuple[str, str]:
        return self.username_edit.text().strip(), self.password_field.text().strip()


def show_login_required(parent=None) -> None:
    QMessageBox.warning(parent, "Authentication Required", LOGIN_REQUIRED_MESSAGE)
