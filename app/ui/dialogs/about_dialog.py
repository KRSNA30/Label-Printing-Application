"""About dialog for application and developer information."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.utils.paths import asset_path


def load_logo(asset_names: tuple[str, ...], max_width: int, max_height: int) -> QPixmap | None:
    logo = None
    for asset_name in asset_names:
        logo = asset_path(asset_name)
        if logo is not None:
            break
    if logo is None:
        return None

    pixmap = QPixmap(str(logo))
    if pixmap.isNull():
        return None
    return pixmap.scaled(
        max_width,
        max_height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class LogoLabel(QLabel):
    def __init__(
        self,
        max_width: int = 140,
        max_height: int = 64,
        parent: QWidget | None = None,
        *,
        asset_names: tuple[str, ...] = ("Company_Logo.jpg", "company_logo.jpg"),
        fallback_text: str = "Company Logo",
    ) -> None:
        super().__init__(parent)
        self.setFixedSize(max_width, max_height)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "QLabel { border: 1px solid #cbd5e1; background: #ffffff; "
            "color: #64748b; font-weight: 600; }"
        )
        self._max_width = max_width
        self._max_height = max_height
        self._asset_names = asset_names
        self._fallback_text = fallback_text
        self.refresh()

    def refresh(self) -> None:
        pixmap = load_logo(self._asset_names, self._max_width - 8, self._max_height - 8)
        if pixmap is None:
            self.setPixmap(QPixmap())
            self.setText(self._fallback_text)
            return
        self.setText("")
        self.setPixmap(pixmap)


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setWindowTitle("About")
        self.setModal(True)
        self.setMinimumWidth(420)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        header.addWidget(
            LogoLabel(
                120,
                70,
                self,
                asset_names=("About_Logo.jpg", "About_Logo.jpeg"),
                fallback_text="About Logo",
            )
        )

        title = QLabel("<b>Label Print Application</b><br>"
                        "<b>1.0.0</b>")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(title, stretch=1)
        root.addLayout(header)

        details = QLabel(
            "Developer: Dev<br>"
            "Email: XYZcr7@abc.com<br>"
            "Company: XYZ India Pvt Ltd"
        )
        details.setTextFormat(Qt.TextFormat.RichText)
        details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(details)

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)
        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(close_button)
        root.addLayout(footer)
