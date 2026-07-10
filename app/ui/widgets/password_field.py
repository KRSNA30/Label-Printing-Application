"""Password input with visibility toggle."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QToolButton, QWidget


class PasswordField(QWidget):
    """eye icon password toggle to show"""

    def __init__(self, placeholder: str = "Password", parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self._line_edit = QLineEdit()
        self._line_edit.setPlaceholderText(placeholder)
        self._line_edit.setEchoMode(QLineEdit.EchoMode.Password)

        self._toggle_btn = QToolButton()
        self._toggle_btn.setText("\U0001F512")  # lock icon initially
        self._toggle_btn.setToolTip("Show password")
        self._toggle_btn.setCheckable(True)
        self._toggle_btn.setFixedSize(32, 32)
        self._toggle_btn.setStyleSheet(
            "QToolButton { border: 1px solid #c5cdd8; border-radius: 4px; background: #ffffff; }"
            "QToolButton:hover { background: #e8f0fe; }"
        )
        self._toggle_btn.toggled.connect(self._on_toggle)

        layout.addWidget(self._line_edit, stretch=1)
        layout.addWidget(self._toggle_btn)

    def _on_toggle(self, visible: bool) -> None:
        if visible:
            self._line_edit.setEchoMode(QLineEdit.EchoMode.Normal)
            self._toggle_btn.setToolTip("Hide password")
            self._toggle_btn.setText("\U0001F441")  # open eye
        else:
            self._line_edit.setEchoMode(QLineEdit.EchoMode.Password)
            self._toggle_btn.setToolTip("Show password")
            self._toggle_btn.setText("\U0001F512")  # lock icon as "closed"

    def text(self) -> str:
        return self._line_edit.text()

    def setText(self, text: str) -> None:
        self._line_edit.setText(text)

    def setEchoMode(self, mode: QLineEdit.EchoMode) -> None:
        self._line_edit.setEchoMode(mode)

    def line_edit(self) -> QLineEdit:
        return self._line_edit
