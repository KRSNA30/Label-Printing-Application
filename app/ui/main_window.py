"""Main application window."""

from __future__ import annotations

import logging

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.direct_service import LocalService
from app.ui.auth_controller import AuthController, LOGIN_REQUIRED_MESSAGE
from app.ui.dialogs.about_dialog import AboutDialog, LogoLabel
from app.ui.dialogs.login_dialog import LoginDialog, SetupAdminDialog, show_login_required
from app.ui.dialogs.logs_dialog import LogsDialog
from app.ui.dialogs.password_dialogs import ChangePasswordDialog
from app.ui.dialogs.user_dialog import UserManagementDialog
from app.ui.dialogs.validation_dialog import ValidationResultsDialog
from app.ui.ribbon import RibbonBar
from app.ui.widgets.upload_widget import UploadWidget
from app.ui.workers.print_worker import PrintWorker

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, api: LocalService) -> None:
        super().__init__()
        self._api = api
        self._auth = AuthController(api, self)
        self._upload_id: int | None = None
        self._validation_passed = False
        self._print_job_id: int | None = None
        self._print_worker: PrintWorker | None = None
        self._last_printer_name: str | None = None

        self.setWindowTitle("Label Print Application")
        self.setMinimumSize(980, 640)
        self.resize(1100, 700)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # Header: ribbon + session status
        header = QHBoxLayout()
        self.ribbon = RibbonBar()
        self.ribbon.login_clicked.connect(self._on_login)
        self.ribbon.logout_clicked.connect(self._on_logout)
        self.ribbon.validate_clicked.connect(self._on_validate)
        self.ribbon.users_clicked.connect(self._on_users)
        self.ribbon.logs_clicked.connect(self._on_logs)
        self.ribbon.about_clicked.connect(self._on_about)
        self.ribbon.change_password_clicked.connect(self._on_change_password)
        self.logo_label = LogoLabel(
            132,
            58,
            self,
            asset_names=("Company_Logo.jpg", "company_logo.jpg", "Company_Logo.jpeg"),
        )
        header.addWidget(self.logo_label)
        header.addWidget(self.ribbon, stretch=1)

        self.session_label = QLabel("Not signed in")
        self.session_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.session_label.setWordWrap(True)
        self.session_label.setMinimumWidth(190)
        self.session_label.setStyleSheet(
            "QLabel { color: #5a6478; font-weight: 600; padding: 4px 8px; }"
        )
        header.addWidget(self.session_label)
        root.addLayout(header)

        # Upload area — expands with window
        self.upload_widget = UploadWidget()
        self.upload_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.upload_widget.setMinimumHeight(210)
        self.upload_widget.file_selected.connect(self._on_file_selected)
        self.upload_widget.upload_reset.connect(self._on_upload_reset)
        root.addWidget(self.upload_widget, stretch=3)

        # Bottom dashboards
        bottom = QHBoxLayout()
        bottom.setSpacing(12)

        print_group = QGroupBox("Printing Dashboard")
        print_layout = QVBoxLayout(print_group)
        print_layout.setSpacing(6)
        self.printer_label = QLabel("Printer: —")
        self.record_label = QLabel("Printing: —")
        self.prn_label = QLabel("Current PRN: —")
        self.printed_label = QLabel("Records Printed: 0")
        self.remaining_label = QLabel("Remaining: 0")
        for lbl in (
            self.printer_label,
            self.record_label,
            self.prn_label,
            self.printed_label,
            self.remaining_label,
        ):
            lbl.setWordWrap(True)
            print_layout.addWidget(lbl)
        print_layout.addStretch()
        print_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bottom.addWidget(print_group, stretch=2)

        status_group = QGroupBox("Print Status")
        status_layout = QVBoxLayout(status_group)
        status_layout.setSpacing(8)
        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        self.ready_label = QLabel("NOT READY TO PRINT")
        self.ready_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ready_label.setWordWrap(True)
        self.ready_label.setMinimumHeight(42)
        self._set_ready_style(ready=False)
        self.ready_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.print_btn = QPushButton("Print")
        self.print_btn.clicked.connect(self._on_print)
        self.print_btn.setMinimumHeight(36)
        self.print_btn.setEnabled(False)

        status_row.addWidget(self.ready_label, stretch=1)
        status_row.addWidget(self.print_btn, stretch=0)
        status_layout.addLayout(status_row)

        status_group.setMinimumWidth(220)
        bottom.addWidget(status_group, stretch=1)

        root.addLayout(bottom, stretch=0)

        self._auth.auth_state_changed.connect(self._on_auth_state_changed)
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._update_status)
        self._status_timer.start(3000)

        self._on_auth_state_changed(self._auth.is_authenticated())
        
        # Defer initial printer detection to avoid blocking startup if spooler is slow.
        # This allows the MainWindow to show immediately after the splash screen finishes.
        QTimer.singleShot(100, self._update_printer_info)

    def _require_login(self) -> bool:
        if not self._auth.is_authenticated():
            show_login_required(self)
            return False
        return True

    def ensure_login(self) -> None:
        if not self._auth.is_authenticated():
            self._on_login()

    def _on_auth_state_changed(self, authenticated: bool) -> None:
        self.ribbon.set_authenticated(authenticated)
        self.upload_widget.set_interactive(authenticated)
        if authenticated:
            user = self._auth.current_user()
            if user:
                self.session_label.setText(f"Signed in: {user.username} ({user.role_name})")
                logger.info("Logged-in user: %s (%s)", user.username, user.role_name)
                self.session_label.setStyleSheet(
                    "QLabel { color: #166534; font-weight: 600; padding: 2px 6px; }"
                )
                self.ribbon.set_role_access(user.role_name, user.permissions)
                self.print_btn.setEnabled("print_labels" in user.permissions or user.is_bootstrap)
        else:
            self.session_label.setText("Not signed in")
            self.session_label.setStyleSheet(
                "QLabel { color: #5a6478; font-weight: 600; padding: 4px 8px; }"
            )
            self._upload_id = None
            self._validation_passed = False
            self.upload_widget.reset()
            self._update_ready_status()
            self.print_btn.setEnabled(False)

    def _on_login(self) -> None:
        if self._auth.is_authenticated():
            return
        dlg = LoginDialog(self)
        if not dlg.exec():
            return
        username, password = dlg.get_credentials()
        try:
            result = self._auth.login(username, password)
        except Exception as exc:
            logger.exception("Login error")
            QMessageBox.critical(self, "Login Error", str(exc))
            return

        if not result.get("success"):
            QMessageBox.warning(self, "Login Failed", result.get("message", "Unknown error"))
            return

        QMessageBox.information(self, "Login", f"Welcome, {result.get('username', '')}")
        if result.get("requires_setup"):
            self._show_setup_admin()

    def _show_setup_admin(self) -> None:
        dlg = SetupAdminDialog(self)
        if dlg.exec():
            username, password = dlg.get_credentials()
            try:
                result = self._auth.setup_admin(username, password)
                if result.get("success"):
                    QMessageBox.information(self, "Setup", result.get("message", "Admin created."))
                else:
                    QMessageBox.warning(
                        self, "Setup Failed", result.get("message", "Could not create admin.")
                    )
            except Exception as exc:
                QMessageBox.critical(self, "Setup Error", str(exc))

    def _on_logout(self) -> None:
        if not self._auth.is_authenticated():
            QMessageBox.information(self, "Logout", LOGIN_REQUIRED_MESSAGE)
            return
        if self._auth.logout():
            QMessageBox.information(self, "Logout", "You have been logged out.")

    def _on_file_selected(self, path: str) -> None:
        if not self._require_login():
            return
        try:
            result = self._api.upload_file(path)
            if result.get("error") == "Login First":
                show_login_required(self)
                return
            self._upload_id = result.get("upload_id")
            self._validation_passed = False
            self._update_ready_status()
            QMessageBox.information(self, "Upload", f"File uploaded (ID: {self._upload_id})")
        except Exception as exc:
            QMessageBox.critical(self, "Upload Error", str(exc))

    def _on_upload_reset(self) -> None:
        self._upload_id = None
        self._validation_passed = False
        self._update_ready_status()
        logger.info("Upload reset by user.")

    def _on_validate(self) -> None:
        if not self._require_login():
            return
        if self._upload_id is None:
            QMessageBox.warning(self, "Validate", "Please upload a file first.")
            return
        try:
            summary = self._api.validate(self._upload_id)
            if summary.get("error") == "Login First":
                show_login_required(self)
                return
            self._validation_passed = summary.get("status") == "passed"
            ValidationResultsDialog(summary, self).exec()
            self._update_ready_status()
        except Exception as exc:
            QMessageBox.critical(self, "Validation Error", str(exc))

    def _on_print(self) -> None:
        if not self._require_login():
            return
        if self._print_worker and self._print_worker.isRunning():
            QMessageBox.warning(self, "Print", "A print job is already in progress.")
            return
        if self._upload_id is None or not self._validation_passed:
            QMessageBox.warning(self, "Print", "Validation must pass before printing.")
            return
        try:
            result = self._api.start_print(self._upload_id)
            if result.get("error") == "Login First":
                show_login_required(self)
                return
            self._print_job_id = result.get("job_id")
            user = self._auth.current_user()
            if user and self._print_job_id:
                self._print_worker = PrintWorker(self._print_job_id, user, self)
                self._print_worker.finished_ok.connect(self._on_print_finished)
                self._print_worker.finished_error.connect(
                    lambda e: QMessageBox.critical(self, "Print Error", e)
                )
                self._print_worker.start()
                QMessageBox.information(
                    self, "Print", f"Print job {self._print_job_id} started in background."
                )
        except Exception as exc:
            QMessageBox.critical(self, "Print Error", str(exc))

    def _on_print_finished(self, count: int) -> None:
        QMessageBox.information(self, "Print Complete", f"Printed {count} records.")
        self._update_status()

    def _on_users(self) -> None:
        if not self._require_login():
            return
        user = self._auth.current_user()
        if user is None:
            return

        # Bootstrap has full access; Admin needs 'create_user' permission
        is_bootstrap = getattr(user, "is_bootstrap", False)
        is_admin = getattr(user, "role_name", "") == "admin"

        can_access = (
            is_bootstrap
            or (is_admin and self._auth.has_permission("create_user"))
            or self._auth.has_permission("change_own_password")
            or self._auth.has_permission("reset_password")
        )
        
        if not can_access:
            QMessageBox.warning(
                self,
                "Access Denied",
                "You do not have permission to access User Management.",
            )
            return
        UserManagementDialog(self._api, self).exec()

    def _on_logs(self) -> None:
        if not self._require_login():
            return
        user = self._auth.current_user()
        if user is None:
            return
        if not (
            self._auth.has_permission("view_logs")
            or self._auth.has_permission("view_own_logs")
            or user.is_bootstrap
        ):
            QMessageBox.warning(self, "Access Denied", "You do not have permission to view logs.")
            return
        is_admin = (
            user.is_bootstrap
            or (user.role_name == "admin" and self._auth.has_permission("view_logs"))
        )
        LogsDialog(
            self._api,
            is_admin=is_admin,
            username=user.username,
            parent=self,
        ).exec()



    def _on_about(self) -> None:
        AboutDialog(self).exec()

    def _on_change_password(self) -> None:
        if not self._require_login():
            return
        if not self._auth.has_permission("change_own_password"):
            QMessageBox.warning(
                self,
                "Access Denied",
                "You do not have permission to change your password.",
            )
            return

        dlg = ChangePasswordDialog(self)
        if not dlg.exec():
            return
        _, new_pw = dlg.get_passwords()
        try:
            result = self._api.change_own_password("", new_pw)
        except Exception as exc:
            QMessageBox.critical(self, "Password Change Error", str(exc))
            return
        if result.get("success"):
            QMessageBox.information(self, "Success", "Your password has been changed.")
        else:
            QMessageBox.warning(
                self,
                "Error",
                result.get("message", "Failed to change password."),
            )

    def _set_ready_style(self, *, ready: bool) -> None:
        if ready:
            self.ready_label.setText("READY TO PRINT")
            self.ready_label.setStyleSheet(
                "QLabel { color: #ffffff; background: #16a34a; padding: 8px 10px; "
                "font-weight: bold; font-size: 11pt; border-radius: 6px; }"
            )
        else:
            self.ready_label.setText("NOT READY TO PRINT")
            self.ready_label.setStyleSheet(
                "QLabel { color: #ffffff; background: #dc2626; padding: 8px 10px; "
                "font-weight: bold; font-size: 11pt; border-radius: 6px; }"
            )

    def _update_printer_info(self) -> None:
        try:
            info = self._api.default_printer()
            printer = info.get("printer") or "N/A"
            # Only log when the printer name changes to avoid flooding logs
            if printer != self._last_printer_name:
                logger.info(
                    "Printer changed: %s -> %s (available=%s)",
                    self._last_printer_name,
                    printer,
                    info.get("available"),
                )
                self._last_printer_name = printer
            self.printer_label.setText(f"<b>Printer:</b> {printer}")
        except Exception:
            logger.exception("Printer detection failed")
            self.printer_label.setText("<b>Printer:</b> N/A")

    def _update_ready_status(self) -> None:
        ready = False
        if self._auth.is_authenticated() and self._upload_id and self._validation_passed:
            try:
                info = self._api.print_ready(self._upload_id)
                ready = info.get("ready", False)
            except Exception:
                ready = False
        self._set_ready_style(ready=ready)

    def _update_status(self) -> None:
        self._update_printer_info()
        self._update_ready_status()
        if self._print_job_id and self._auth.is_authenticated():
            try:
                status = self._api.print_status(self._print_job_id)
                total = status.get("total_records", 0)
                current = status.get("records_printed", 0)
                self.record_label.setText(f"<b>Printing:</b> Record {current} of {total}")
                prn = status.get("current_prn") or "N/A"
                self.prn_label.setText(f"<b>Current PRN:</b> {prn}")
                self.printed_label.setText(f"<b>Records Printed:</b> {current}")
                self.remaining_label.setText(
                    f"<b>Remaining:</b> {status.get('remaining_records', 0)}"
                )
            except Exception:
                pass
