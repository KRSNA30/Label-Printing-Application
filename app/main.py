"""Application entry point — Direct Service Architecture (No FastAPI)."""

from __future__ import annotations

import logging
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QSplashScreen

from app.database.engine import get_db, init_database
from app.services.print_service import PrintService
from app.ui.direct_service import LocalService
from app.ui.main_window import MainWindow
from app.utils.logging_config import setup_logging
from app.utils.paths import asset_path, executable_path
from config.settings import get_settings

logger = logging.getLogger(__name__)


def main() -> int:
    setup_logging()
    settings = get_settings()
    logger.info("Starting %s v%s (Pure Desktop Mode)", settings.app_name, settings.app_version)
    logger.info("Executable path: %s", executable_path())
    logger.info("Database location: %s", settings.database_path)

    logger.info("Starting database initialization...")
    init_database()
    logger.info("Database initialization complete.")

    try:
        logger.info("Performing initial printer detection...")
        with get_db() as session:
            printer = PrintService(session).get_default_printer()
            logger.info("Printer detected at startup: %s", printer or "None")
    except Exception:
        logger.exception("Startup printer detection failed")

    logger.info("Initializing QApplication...")
    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName(settings.app_name)

    from app.ui.theme import apply_theme

    logger.info("Applying theme...")
    apply_theme(qt_app)
    logger.info("Theme applied.")

    logger.info("Preparing splash screen...")
    # ── Splash Screen ──────────────────────────────────────────────────────
    splash_pix = QPixmap(480, 280)
    splash_pix.fill(QColor("#ffffff"))  # Clean white background
    
    logo_path = asset_path("company_logo.jpg")
    if logo_path:
        logo_pix = QPixmap(str(logo_path))
        if not logo_pix.isNull():
            # Scale logo to fit nicely (with margin)
            scaled_logo = logo_pix.scaled(
                380, 180, 
                Qt.AspectRatioMode.KeepAspectRatio, 
                Qt.TransformationMode.SmoothTransformation
            )
            
            painter = QPainter(splash_pix)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            # Center the logo
            x = (splash_pix.width() - scaled_logo.width()) // 2
            y = (splash_pix.height() - scaled_logo.height()) // 2 - 20
            painter.drawPixmap(x, y, scaled_logo)
            
            # Version footer
            ver_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
            painter.setFont(ver_font)
            painter.setPen(QColor("#64748b"))
            painter.drawText(
                splash_pix.rect().adjusted(0, 0, -20, -15),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
                f"v{settings.app_version}",
            )
            painter.end()
        else:
            logger.warning("Splash logo pixmap is null: %s", logo_path)
    else:
        logger.warning("Splash logo asset not found")
        # Fallback to text if image missing
        painter = QPainter(splash_pix)
        painter.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        painter.setPen(QColor("#1e293b"))
        painter.drawText(splash_pix.rect(), Qt.AlignmentFlag.AlignCenter, "Label Application")
        painter.end()

    logger.info("Showing splash screen...")
    splash = QSplashScreen(splash_pix, Qt.WindowType.WindowStaysOnTopHint)
    splash.show()
    qt_app.processEvents()
    logger.info("Splash screen displayed.")

    # Internal services called directly.
    service = LocalService()

    try:
        logger.info("Instantiating MainWindow...")
        window = MainWindow(service)
        logger.info("MainWindow instantiated.")
        
        logger.info("Finishing splash screen...")
        splash.finish(window)
        window.show()
        
        # Trigger login immediately after showing window if not authenticated
        QTimer.singleShot(500, window.ensure_login)
    except Exception as exc:
        err_msg = f"A critical error occurred during application startup:\n\n{exc}"
        logger.exception(err_msg)
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.critical(None, "Fatal Error", err_msg)
        splash.close()
        return 1

    logger.info("Entering main event loop...")
    exit_code = qt_app.exec()
    logger.info("Event loop exited with code: %d", exit_code)
    # service doesn't need explicit close
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
