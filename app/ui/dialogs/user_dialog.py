"""User management dialog (admin only)."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from app.auth.password import validate_password_strength
from app.ui.direct_service import LocalService
from app.ui.widgets.password_field import PasswordField

ROLE_OPTIONS = [
    ("Standard User", "standard"),
    ("Administrator", "admin"),
]


class UserManagementDialog(QDialog):
    def __init__(self, api: LocalService, parent=None) -> None:
        super().__init__(parent)
        self._api = api
        me = api.me()
        self._is_bootstrap = me.get("is_bootstrap", False)
        self._role = me.get("role", "")
        self._permissions = me.get("permissions", [])
        self._can_manage = self._is_bootstrap or (
            self._role == "admin" and "create_user" in self._permissions
        )
        self._can_disable = self._is_bootstrap or "disable_user" in self._permissions
        self._can_reset = self._is_bootstrap or (
            self._role == "admin" and "reset_password" in self._permissions
        )
        self._can_change_own = self._is_bootstrap or "change_own_password" in self._permissions

        self.setWindowTitle("User Management")
        self.resize(860, 500)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Header bar
        header_layout = QHBoxLayout()
        title_label = QLabel("User Management")
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold; color: #1e293b;")
        header_layout.addWidget(title_label)
        header_layout.addStretch()

        show_dialog_password_menu = self._can_reset or (
            self._can_change_own and self._role != "standard"
        )
        if show_dialog_password_menu:
            self._gear_btn = self._build_gear_button()
            header_layout.addWidget(self._gear_btn)

        if self._can_manage:
            self.search_input = QLineEdit()
            self.search_input.setPlaceholderText("Search username or role...")
            self.search_input.setFixedWidth(240)
            self.search_input.setMinimumHeight(34)
            self.search_input.textChanged.connect(self._on_search_changed)
            header_layout.addWidget(self.search_input)

            refresh_btn = QPushButton("Refresh")
            refresh_btn.setMinimumHeight(34)
            refresh_btn.clicked.connect(self._load_users)
            header_layout.addWidget(refresh_btn)

            create_btn = QPushButton("Create New User")
            create_btn.setProperty("primary", True)
            create_btn.setMinimumHeight(34)
            create_btn.clicked.connect(self._create_user)
            header_layout.addWidget(create_btn)

        layout.addLayout(header_layout)

        if self._can_manage:
            self.table = QTableWidget()
            self.table.setColumnCount(6)
            self.table.setHorizontalHeaderLabels(
                ["No.", "ID", "Username", "Role", "Status", "Action"]
            )
            self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)

            self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            self.table.setShowGrid(False)
            self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

            self.table.setStyleSheet("""
                QTableWidget {
                    border: 1px solid #e2e8f0;
                    border-radius: 8px;
                    background-color: white;
                    gridline-color: transparent;
                    selection-background-color: #dbeafe;
                    selection-color: #1e40af;
                    outline: none;
                }
                QHeaderView::section {
                    background-color: #f8fafc;
                    padding: 10px 8px;
                    border: none;
                    border-bottom: 2px solid #e2e8f0;
                    font-weight: bold;
                    color: #475569;
                }
                QTableWidget::item {
                    padding: 8px 6px;
                    border-bottom: 1px solid #f1f5f9;
                }
                QTableWidget::item:selected {
                    background-color: #dbeafe;
                    color: #1e40af;
                }
            """)

            hdr = self.table.horizontalHeader()
            hdr.setStretchLastSection(False)
            hdr.setMinimumSectionSize(60)
            hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
            hdr.resizeSection(5, 100)

            self.table.verticalHeader().setVisible(False)
            layout.addWidget(self.table, stretch=1)

            footer_layout = QHBoxLayout()
            footer_layout.setSpacing(10)

            self.enable_btn = QPushButton("Enable User")
            self.enable_btn.clicked.connect(self._enable_selected)

            self.disable_btn = QPushButton("Disable User")
            self.disable_btn.clicked.connect(self._disable_selected)

            for b in (self.enable_btn, self.disable_btn):
                b.setMinimumHeight(38)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                footer_layout.addWidget(b)

            footer_layout.addStretch()
            layout.addLayout(footer_layout)

            self.table.itemSelectionChanged.connect(self._update_button_states)
            self._update_button_states()
            self._load_users()
        else:
            hint = QLabel("Use the password settings gear in the ribbon to change your password.")
            hint.setWordWrap(True)
            hint.setStyleSheet("color: #64748b; font-size: 11pt; padding: 24px;")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(hint, stretch=1)

    def _build_gear_button(self) -> QToolButton:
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
        if self._can_change_own:
            change_action = menu.addAction("Change My Password")
            change_action.triggered.connect(self._change_my_password)
        if self._can_reset:
            reset_action = menu.addAction("Reset User Password")
            reset_action.triggered.connect(self._reset_user_password)
        btn.setMenu(menu)
        return btn

    def _get_selected_user_id(self) -> int | None:
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.warning(
                self, "Selection Required",
                "Please select a user from the list first."
            )
            return None
        id_item = self.table.item(idx, 1)
        return int(id_item.text()) if id_item else None

    def _on_search_changed(self) -> None:
        self._load_users()

    def _update_button_states(self) -> None:
        idx = self.table.currentRow()
        enabled = idx >= 0 and self._can_disable
        self.enable_btn.setEnabled(enabled)
        self.disable_btn.setEnabled(enabled)

    def _load_users(self) -> None:
        try:
            users = self._api.list_users()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        search_text = self.search_input.text().lower().strip()
        filtered = []
        for u in users:
            if not search_text:
                filtered.append(u)
                continue
            match = (
                search_text in u.get("username", "").lower() or
                search_text in u.get("role_name", "").lower()
            )
            if match:
                filtered.append(u)

        self.table.setRowCount(len(filtered))

        def _mk(text: str) -> QTableWidgetItem:
            it = QTableWidgetItem(text)
            it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            return it

        trash_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon)

        for i, user in enumerate(filtered):
            role_display = user.get("role_name", "").title()
            if role_display == "Standard":
                role_display = "Standard User"

            self.table.setItem(i, 0, _mk(str(i + 1)))
            self.table.setItem(i, 1, _mk(str(user.get("id", ""))))
            self.table.setItem(i, 2, _mk(user.get("username", "")))
            self.table.setItem(i, 3, _mk(role_display))

            is_active = user.get("is_active", True)
            status_text = "\u25cf Active" if is_active else "\u25cf Disabled"
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            font = status_item.font()
            font.setBold(True)
            status_item.setFont(font)
            if is_active:
                status_item.setForeground(QColor("#16a34a"))
            else:
                status_item.setForeground(QColor("#dc2626"))
            self.table.setItem(i, 4, status_item)

            del_btn = QPushButton()
            del_btn.setIcon(trash_icon)
            del_btn.setIconSize(QSize(18, 18))
            del_btn.setToolTip("Delete User")
            del_btn.setFixedSize(36, 32)
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.setStyleSheet("""
                QPushButton {
                    border: 1px solid transparent;
                    border-radius: 6px;
                    background: transparent;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #fee2e2;
                    border: 1px solid #fecaca;
                }
                QPushButton:pressed {
                    background-color: #fecaca;
                }
            """)

            del_btn.clicked.connect(lambda _, row=i: self._delete_from_row(row))

            container = QWidget()
            cont_layout = QHBoxLayout(container)
            cont_layout.setContentsMargins(0, 0, 0, 0)
            cont_layout.setSpacing(0)
            cont_layout.addWidget(del_btn, 0, Qt.AlignmentFlag.AlignCenter)
            cont_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setCellWidget(i, 5, container)

        self.table.resizeRowsToContents()
        self._update_button_states()

    def _create_user(self) -> None:
        dlg = CreateUserDialog(self)
        if dlg.exec():
            username, password, role = dlg.get_data()
            try:
                self._api.create_user(username, password, role)
                QMessageBox.information(self, "Success", f"User '{username}' created.")
                self._load_users()
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def _enable_selected(self) -> None:
        uid = self._get_selected_user_id()
        if uid:
            try:
                self._api.enable_user(uid)
                self._load_users()
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def _disable_selected(self) -> None:
        uid = self._get_selected_user_id()
        if uid:
            try:
                self._api.disable_user(uid)
                self._load_users()
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def _delete_from_row(self, row: int) -> None:
        self.table.setCurrentCell(row, 0)
        self._delete_selected()

    def _delete_selected(self) -> None:
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.warning(
                self, "Selection Required",
                "Please select a user from the list first."
            )
            return
        id_item = self.table.item(idx, 1)
        username_item = self.table.item(idx, 2)
        if id_item is None or username_item is None:
            return
        user_id = int(id_item.text())
        username = username_item.text()
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete user "
            f"'{username}' (ID: {user_id})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self._api.delete_user(user_id)
                self._load_users()
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def _change_my_password(self) -> None:
        from app.ui.dialogs.password_dialogs import ChangePasswordDialog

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

    def _reset_user_password(self) -> None:
        from app.ui.dialogs.password_dialogs import ResetUserPasswordDialog

        dlg = ResetUserPasswordDialog(self._api, self)
        dlg.exec()


class CreateUserDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create User")
        self.setMinimumWidth(360)

        layout = QFormLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        self.username = QLineEdit()
        self.password_field = PasswordField("Password")
        self.role = QComboBox()
        for label, _ in ROLE_OPTIONS:
            self.role.addItem(label)

        layout.addRow("Username:", self.username)
        layout.addRow("Password:", self.password_field)
        layout.addRow("Role:", self.role)

        hint = QLabel("Password: 8+ chars, upper, lower, number, symbol.")
        hint.setWordWrap(True)
        layout.addRow(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _validate_and_accept(self) -> None:
        username = self.username.text().strip()
        if not username:
            QMessageBox.warning(self, "Validation", "Username is required.")
            return
        pw = self.password_field.text().strip()
        valid, error = validate_password_strength(pw)
        if not valid:
            QMessageBox.warning(self, "Weak Password", error)
            return
        self.accept()

    def get_data(self) -> tuple[str, str, str]:
        role_index = self.role.currentIndex()
        return (
            self.username.text().strip(),
            self.password_field.text().strip(),
            ROLE_OPTIONS[role_index][1],
        )
