"""Application-wide light theme with accessible contrast."""

from __future__ import annotations

APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #f4f6f9;
    color: #1a1a2e;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
}

QLabel {
    color: #1a1a2e;
    background: transparent;
}

QPushButton {
    background-color: #ffffff;
    color: #1a1a2e;
    border: 1px solid #c5cdd8;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: 600;
    min-height: 28px;
}

QPushButton:hover {
    background-color: #e8f0fe;
    border-color: #4a7fc1;
    color: #0d3b7a;
}

QPushButton:pressed {
    background-color: #d2e3fc;
}

QPushButton:disabled {
    background-color: #eceff3;
    color: #8a94a6;
    border-color: #d8dde5;
}

QPushButton[primary="true"] {
    background-color: #2563eb;
    color: #ffffff;
    border-color: #1d4ed8;
}

QPushButton[primary="true"]:hover {
    background-color: #1d4ed8;
    color: #ffffff;
}

QPushButton[primary="true"]:disabled {
    background-color: #93b4f5;
    color: #e8eef8;
    border-color: #93b4f5;
}

QLineEdit, QComboBox, QTextEdit {
    background-color: #ffffff;
    color: #1a1a2e;
    border: 1px solid #c5cdd8;
    border-radius: 4px;
    padding: 6px 8px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}

QLineEdit:focus, QComboBox:focus {
    border-color: #2563eb;
}

QTableWidget {
    background-color: #ffffff;
    color: #1a1a2e;
    gridline-color: #e2e6ed;
    border: 1px solid #c5cdd8;
    border-radius: 4px;
}

QHeaderView::section {
    background-color: #e8ecf2;
    color: #1a1a2e;
    padding: 6px;
    border: none;
    border-right: 1px solid #d0d7e2;
    font-weight: 600;
}

QGroupBox {
    font-weight: 600;
    border: 1px solid #c5cdd8;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 16px;
    background-color: #ffffff;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #1a1a2e;
}

QStatusBar {
    background-color: #e8ecf2;
    color: #1a1a2e;
}

QMessageBox {
    background-color: #ffffff;
}
"""


def apply_theme(app) -> None:
    app.setStyleSheet(APP_STYLESHEET)
