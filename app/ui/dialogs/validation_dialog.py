"""Validation results dialog."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class ValidationResultsDialog(QDialog):
    def __init__(self, summary: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Validation Results")
        self.resize(700, 500)

        layout = QVBoxLayout(self)

        stats = QHBoxLayout()
        stats.addWidget(QLabel(f"Total Rows: {summary.get('total_rows', 0)}"))
        stats.addWidget(QLabel(f"Passed: {summary.get('passed_rows', 0)}"))
        stats.addWidget(QLabel(f"Failed: {summary.get('failed_rows', 0)}"))
        status = summary.get("status", "unknown").upper()
        status_label = QLabel(f"Status: {status}")
        if status == "PASSED":
            status_label.setStyleSheet("font-weight: bold; color: #16a34a;")
        elif status == "FAILED":
            status_label.setStyleSheet("font-weight: bold; color: #dc2626;")
        else:
            status_label.setStyleSheet("font-weight: bold; color: #475569;")
        stats.addWidget(status_label)
        layout.addLayout(stats)

        self.table = QTableWidget()
        errors = summary.get("errors", [])
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Row", "Column", "Value", "Error"])
        self.table.setRowCount(len(errors))

        for i, err in enumerate(errors):
            self.table.setItem(i, 0, QTableWidgetItem(str(err.get("row_number", ""))))
            self.table.setItem(i, 1, QTableWidgetItem(str(err.get("column_name", ""))))
            self.table.setItem(i, 2, QTableWidgetItem(str(err.get("cell_value", "") or "")))
            self.table.setItem(i, 3, QTableWidgetItem(str(err.get("error_description", ""))))

        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.table.setStyleSheet("""
            QTableWidget { 
                border: 1px solid #e2e8f0; 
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
                padding: 6px;
                border-bottom: 1px solid #f1f5f9;
            }
            QTableWidget::item:selected {
                background-color: #dbeafe;
                color: #1e40af;
            }
        """)
        
        self.table.resizeColumnsToContents()
        layout.addWidget(self.table)
