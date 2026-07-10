"""Drag-and-drop file upload widget."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

ALLOWED = {".xlsx", ".xls", ".csv"}


class UploadWidget(QGroupBox):
    file_selected = pyqtSignal(str)
    upload_reset = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__("File Upload", parent)
        self.setAcceptDrops(True)
        self._enabled = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 14, 10, 10)
        layout.setSpacing(8)

        self.label = QLabel("Drag & Drop Excel/CSV file here\n(.xlsx, .xls, .csv)")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setMinimumHeight(80)
        self.label.setStyleSheet(
            "QLabel { border: 2px dashed #9aa8bc; border-radius: 8px; "
            "padding: 24px; background: #ffffff; color: #4a5568; }"
        )

        btn_row = QHBoxLayout()
        self.browse_btn = QPushButton("Browse...")
        self.browse_btn.clicked.connect(self._browse)
        
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.reset)
        
        btn_row.addStretch()
        btn_row.addWidget(self.browse_btn)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addStretch()

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.label, stretch=1)
        layout.addLayout(btn_row)
        layout.addWidget(self.status_label)

    def set_interactive(self, enabled: bool) -> None:
        self._enabled = enabled
        self.browse_btn.setEnabled(enabled)
        self.refresh_btn.setEnabled(enabled)
        self.setAcceptDrops(enabled)
        if enabled:
            self.label.setStyleSheet(
                "QLabel { border: 2px dashed #9aa8bc; border-radius: 8px; "
                "padding: 24px; background: #ffffff; color: #4a5568; }"
            )
        else:
            self.label.setStyleSheet(
                "QLabel { border: 2px dashed #d0d7e2; border-radius: 8px; "
                "padding: 24px; background: #eceff3; color: #8a94a6; }"
            )
            self.label.setText("Log in to upload files")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if not self._enabled:
            event.ignore()
            return
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if Path(url.toLocalFile()).suffix.lower() in ALLOWED:
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        if not self._enabled:
            event.ignore()
            return
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if Path(path).suffix.lower() in ALLOWED:
                self._set_file(path)
                self.file_selected.emit(path)
                return
        self.status_label.setText("Rejected: only .xlsx, .xls, .csv allowed")

    def _browse(self) -> None:
        if not self._enabled:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select File",
            "",
            "Spreadsheets (*.xlsx *.xls *.csv)",
        )
        if path:
            self._set_file(path)
            self.file_selected.emit(path)

    def _set_file(self, path: str) -> None:
        self.label.setText(f"Selected: {Path(path).name}")
        self.status_label.setText(path)

    def reset(self) -> None:
        self.label.setText("Drag & Drop Excel/CSV file here\n(.xlsx, .xls, .csv)")
        self.status_label.setText("")
        self.upload_reset.emit()
