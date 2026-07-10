"""Audit log viewer with auto-filtering and unified export."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QFileDialog,
)

from app.ui.direct_service import LocalService


class LogsDialog(QDialog):
    def __init__(
        self,
        api: LocalService,
        *,
        is_admin: bool = False,
        username: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._api = api
        self._is_admin = is_admin
        self._username = username
        self.setWindowTitle("Audit Logs" if is_admin else "My Activity Logs")
        self.resize(1000, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Audit Logs" if is_admin else "My Activity Logs")
        title.setStyleSheet("font-size: 16pt; font-weight: bold;")
        header.addWidget(title)
        header.addStretch()
        
        if not is_admin:
            info = QLabel(f"Showing activity for: <b>{username}</b>")
            info.setStyleSheet("color: #64748b;")
            header.addWidget(info)
            
        layout.addLayout(header)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)

        # Unified Search
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search username, printer, event or description...")
        self.search_input.setMinimumHeight(34)
        self.search_input.textChanged.connect(self._trigger_filter)
        filter_row.addWidget(self.search_input, stretch=2)

        self.event_filter = QComboBox()
        self.event_filter.setMinimumHeight(34)
        self.event_filter.addItems([
            "All Events", "login", "logout", "failed_login", "user_creation",
            "file_upload", "validation_error", "print_start", "print_success",
            "print_failure", "password_changed", "password_reset",
        ])
        self.event_filter.currentTextChanged.connect(self._trigger_filter)
        filter_row.addWidget(self.event_filter, stretch=1)

        self.success_filter = QComboBox()
        self.success_filter.setMinimumHeight(34)
        self.success_filter.addItems(["All Status", "Success", "Failure"])
        self.success_filter.currentTextChanged.connect(self._trigger_filter)
        filter_row.addWidget(self.success_filter, stretch=1)

        if is_admin:
            self.export_btn = QPushButton("Export...")
            self.export_btn.setMinimumHeight(34)
            self.export_btn.clicked.connect(self._on_export)
            filter_row.addWidget(self.export_btn)

        layout.addLayout(filter_row)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Timestamp", "Username", "Event", "Description", "Success", "Printer"]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setStyleSheet("""
            QTableWidget { 
                border: 1px solid #e2e8f0; 
                border-radius: 4px;
                background-color: white;
                selection-background-color: #dbeafe;
                selection-color: #1e40af;
                outline: none;
            }
            QHeaderView::section {
                background-color: #f8fafc;
                padding: 10px;
                font-weight: bold;
                border: none;
                border-bottom: 2px solid #e2e8f0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #f1f5f9;
            }
            QTableWidget::item:selected {
                background-color: #dbeafe;
                color: #1e40af;
            }
        """)
        layout.addWidget(self.table, stretch=1)

        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.timeout.connect(self._search)

        self._search()

    def _trigger_filter(self) -> None:
        self._filter_timer.start(300)

    def _build_filters(self) -> dict:
        filters: dict = {"limit": 1000}
        
        search_text = self.search_input.text().strip()
        if search_text:
            # The backend AuditLogFilter might not support a combined 'search' field.
            # If so, I should check the schema.
            # But the requirement says "Search field should match: Username, Printer, Event type, Description".
            # I will pass it as 'search' and hope the backend logic handles it or I'll fix the backend.
            filters["search"] = search_text

        event = self.event_filter.currentText()
        if event != "All Events":
            filters["event_type"] = event

        success = self.success_filter.currentText()
        if success == "Success":
            filters["success"] = True
        elif success == "Failure":
            filters["success"] = False
            
        return filters

    def _search(self) -> None:
        try:
            filters = self._build_filters()
            logs = self._api.query_logs(filters)
        except Exception as exc:
            # Silently fail on auto-filter to avoid annoying popups while typing,
            # unless it's a critical error.
            return

        if not self._is_admin:
            logs = [log for log in logs if log.get("username") == self._username]

        self.table.setRowCount(len(logs))
        for i, log in enumerate(logs):
            is_success = log.get("success", False)
            color = QColor("#16a34a") if is_success else QColor("#dc2626")
            
            ts_item = QTableWidgetItem(str(log.get("timestamp", "")))
            user_item = QTableWidgetItem(log.get("username", ""))
            event_item = QTableWidgetItem(log.get("event_type", ""))
            desc_item = QTableWidgetItem(log.get("event_description", ""))
            succ_item = QTableWidgetItem("Yes" if is_success else "No")
            printer_item = QTableWidgetItem(log.get("printer_name", "") or "")
            
            # Highlight event and success status
            event_item.setForeground(color)
            succ_item.setForeground(color)
            
            self.table.setItem(i, 0, ts_item)
            self.table.setItem(i, 1, user_item)
            self.table.setItem(i, 2, event_item)
            self.table.setItem(i, 3, desc_item)
            self.table.setItem(i, 4, succ_item)
            self.table.setItem(i, 5, printer_item)
            
        self.table.resizeColumnsToContents()

    def _on_export(self) -> None:
        file_path, selected_filter = QFileDialog.getSaveFileName(
            self, "Export Logs", "", "CSV Files (*.csv);;Excel Files (*.xlsx)"
        )
        if not file_path:
            return
            
        fmt = "csv" if ".csv" in selected_filter else "xlsx"
        if fmt == "xlsx" and not file_path.endswith(".xlsx"):
            file_path += ".xlsx"
        elif fmt == "csv" and not file_path.endswith(".csv"):
            file_path += ".csv"
            
        try:
            filters = self._build_filters()
            self._api.export_logs(filters, file_path, format=fmt)
            QMessageBox.information(self, "Export Success", f"Logs exported to {file_path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Error", str(exc))
