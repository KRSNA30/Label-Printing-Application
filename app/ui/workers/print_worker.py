"""Background print worker using QThread."""

from __future__ import annotations

import logging

from PyQt6.QtCore import QThread, pyqtSignal

from app.auth.session import UserContext
from app.database.engine import get_session_factory
from app.services.print_service import PrintService

logger = logging.getLogger(__name__)


class PrintWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_ok = pyqtSignal(int)
    finished_error = pyqtSignal(str)

    def __init__(self, job_id: int, actor: UserContext, parent=None) -> None:
        super().__init__(parent)
        self._job_id = job_id
        self._actor = actor

    def run(self) -> None:
        from app.database.models import PrintJob

        session = get_session_factory()()
        try:
            svc = PrintService(session)
            svc.execute_print_job(self._job_id, self._actor)
            job = session.get(PrintJob, self._job_id)
            if job is None:
                self.finished_error.emit(f"Print job {self._job_id} not found after execution.")
                return
            if job.status == "success":
                self.finished_ok.emit(job.printed_count)
                return
            self.finished_error.emit(
                f"Print job {self._job_id} {job.status}. Printed {job.printed_count}/{job.total_records} records."
            )
        except Exception as exc:
            logger.exception("Print worker failed")
            self.finished_error.emit(str(exc))
        finally:
            session.close()
