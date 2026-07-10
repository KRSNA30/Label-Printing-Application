"""Phase 10: Print engine with win32print."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import UserContext
from app.database.models import PrintHistory, PrintJob, Upload
from app.schemas.printing import PrintJobResponse, PrintStatusResponse
from app.services.audit_service import AuditService, EVENT_TYPES
from app.services.prn_generator import build_prn_block, extract_pc_value
from app.services.validation_service import ValidationService
from config.settings import get_settings

logger = logging.getLogger(__name__)

try:
    import win32print
    import win32api

    _HAS_WIN32 = True
except ImportError:
    win32print = None  # type: ignore
    win32api = None  # type: ignore
    _HAS_WIN32 = False


class PrintService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._audit = AuditService(session)
        self._settings = get_settings()
        self._cancel_flag = False

    def get_default_printer(self) -> str | None:
        if not _HAS_WIN32:
            return None
        try:
            return win32print.GetDefaultPrinter()
        except Exception as exc:
            logger.error("Failed to get default printer: %s", exc)
            return None

    def is_printer_available(self, printer_name: str | None = None) -> bool:
        if not _HAS_WIN32:
            return False
        try:
            name = printer_name or self.get_default_printer()
            if not name:
                return False
            # Check LOCAL and CONNECTIONS (Network) printers
            printers = []
            for flag in (win32print.PRINTER_ENUM_LOCAL, win32print.PRINTER_ENUM_CONNECTIONS):
                try:
                    printers.extend([p[2] for p in win32print.EnumPrinters(flag)])
                except Exception:
                    continue
            return name in printers
        except Exception as exc:
            logger.error("Printer availability check failed: %s", exc)
            return False

    def check_print_ready(self, upload_id: int) -> bool:
        upload = self._session.get(Upload, upload_id)
        if upload is None:
            return False
        if upload.validation_status != "passed":
            return False
        return self.is_printer_available()

    def create_print_job(self, actor: UserContext, upload_id: int) -> PrintJobResponse:
        upload = self._session.get(Upload, upload_id)
        if upload is None:
            raise ValueError("Upload not found")
        if upload.validation_status != "passed":
            raise ValueError("Validation must pass before printing")

        printer = self.get_default_printer()
        if not printer:
            raise ValueError("No default printer available")
        if not self.is_printer_available(printer):
            raise ValueError(f"Default printer '{printer}' is not available")

        job = PrintJob(
            user_id=actor.user_id,
            upload_id=upload_id,
            status="pending",
            total_records=upload.passed_rows,
            printed_count=0,
            printer_name=printer,
        )
        self._session.add(job)
        self._session.flush()

        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["PRINT_START"],
            description=f"Print job {job.id} started for {upload.filename}",
            printer_name=printer,
            details={"job_id": job.id, "total_records": job.total_records},
        )

        return PrintJobResponse(
            job_id=job.id,
            status=job.status,
            total_records=job.total_records,
            printed_count=0,
            printer_name=printer,
            message="Print job created",
        )

    def get_job_status(self, job_id: int) -> PrintStatusResponse:
        job = self._session.get(PrintJob, job_id)
        if job is None:
            raise ValueError("Print job not found")

        current_prn = None
        last = self._session.scalar(
            select(PrintHistory)
            .where(PrintHistory.print_job_id == job_id)
            .order_by(PrintHistory.record_number.desc())
            .limit(1)
        )
        if last:
            current_prn = next(
                (line for line in last.prn_payload.splitlines() if line.startswith("{PC00;")),
                None,
            ) if last.prn_payload else None

        return PrintStatusResponse(
            job_id=job.id,
            status=job.status,
            current_record=job.printed_count,
            total_records=job.total_records,
            current_prn=current_prn,
            printer_name=job.printer_name,
            records_printed=job.printed_count,
            remaining_records=max(0, job.total_records - job.printed_count),
            is_ready=job.status in ("pending", "printing"),
        )

    def cancel_print(self) -> None:
        self._cancel_flag = True

    def execute_print_job(self, job_id: int, actor: UserContext) -> None:
        """Run in background thread — processes all records with one spooler doc."""
        job = self._session.get(PrintJob, job_id)
        if job is None:
            logger.error("Print job %s not found in database", job_id)
            return

        upload = self._session.get(Upload, job.upload_id)
        if upload is None:
            logger.error("Upload for job %s not found", job_id)
            return

        logger.info("Starting execution of Print Job %s (Printer: %s, Records: %s)", 
                    job_id, job.printer_name, job.total_records)
        job.status = "printing"
        self._session.commit()

        val_svc = ValidationService(self._session)
        df = val_svc._load_dataframe(upload.file_path, upload.file_type)
        pc_col = val_svc._resolve_columns(df.columns.tolist())

        if not _HAS_WIN32:
            msg = "win32print not available"
            logger.error(msg)
            job.status = "failed"
            self._session.commit()
            return

        hprinter = None
        hjob = None
        page_started = False
        doc_started = False
        had_submission_failure = False
        try:
            hprinter = win32print.OpenPrinter(job.printer_name)
            job_info = (f"Job {job.id} - {upload.filename}", None, "RAW")
            hjob = win32print.StartDocPrinter(hprinter, 1, job_info)
            doc_started = True
            win32print.StartPagePrinter(hprinter)
            page_started = True
            logger.info("Windows Spooler Job %s started for printer: %s", hjob, job.printer_name)

            record_num = 0
            for idx, row in df.iterrows():
                if self._cancel_flag:
                    logger.info("Print Job %s cancelled by user", job_id)
                    job.status = "cancelled"
                    break

                pc_val = val_svc._get_cell(row, pc_col)
                pc_value = extract_pc_value(pc_val)

                if not pc_value or not val_svc._is_valid_pc_value(pc_value):
                    logger.warning("Skipping record (Row %s): Invalid PC value", idx)
                    continue

                record_num += 1
                prn = build_prn_block(pc_value)
                
                try:
                    # Write to spooler (RAW mode)
                    win32print.WritePrinter(hprinter, prn.encode("latin-1"))
                    success, error = True, None
                except Exception as e:
                    success, error = False, str(e)
                    had_submission_failure = True
                    logger.error("Failed to write record %s to spooler: %s", record_num, e)
                status_msg = "success" if success else "failed"
                status_note = (
                    f"spooler_job_id={hjob}; status={status_msg}"
                    if hjob is not None
                    else f"status={status_msg}"
                )

                history = PrintHistory(
                    print_job_id=job.id,
                    user_id=actor.user_id,
                    record_number=record_num,
                    prn_payload=prn,
                    printer_name=job.printer_name or "",
                    status=status_msg,
                    error_message=error if error else status_note,
                )
                self._session.add(history)

                if success:
                    job.printed_count += 1
                    self._audit.log(
                        user_id=actor.user_id,
                        username=actor.username,
                        event_type=EVENT_TYPES["PRINT_SUCCESS"],
                        description=f"Record {record_num} printed successfully (Job {job.id})",
                        printer_name=job.printer_name,
                        details={
                            "job_id": job.id,
                            "record": record_num,
                            "pc": pc_value,
                            "spooler_job_id": hjob,
                        },
                    )
                else:
                    self._audit.log(
                        user_id=actor.user_id,
                        username=actor.username,
                        event_type=EVENT_TYPES["PRINT_FAILURE"],
                        description=f"Record {record_num} failed: {error}",
                        success=False,
                        printer_name=job.printer_name,
                        details={
                            "job_id": job.id,
                            "record": record_num,
                            "error": error,
                            "spooler_job_id": hjob,
                        },
                    )

                # Commit progress every record to keep UI updated
                self._session.commit()

            # Finish spooler job
            if page_started:
                win32print.EndPagePrinter(hprinter)
                page_started = False
            if doc_started:
                win32print.EndDocPrinter(hprinter)
                doc_started = False
            logger.info("Windows Spooler Job %s finished successfully", hjob)

        except Exception as exc:
            logger.exception("Critical printer error during job %s", job_id)
            job.status = "failed"
            self._session.commit()
        finally:
            if hprinter and page_started:
                try:
                    win32print.EndPagePrinter(hprinter)
                except Exception:
                    pass
            if hprinter and doc_started:
                try:
                    win32print.EndDocPrinter(hprinter)
                except Exception:
                    pass
            if hprinter:
                win32print.ClosePrinter(hprinter)
                logger.debug("Printer handle closed for job %s", job_id)

        if job.status != "cancelled":
            # Only set success if we actually tried to print everything
            job.status = (
                "success"
                if (job.printed_count == job.total_records and not had_submission_failure)
                else "failed"
            )
            logger.info("Print Job %s execution finished. Status: %s (Printed %s/%s)", 
                        job_id, job.status, job.printed_count, job.total_records)
        
        job.completed_at = datetime.now(timezone.utc)
        self._session.commit()

    def _send_to_printer(self, printer_name: str, prn_data: str) -> tuple[bool, str | None]:
        if not _HAS_WIN32:
            logger.error("RAW print failed: win32print not available")
            return False, "win32print not available"

        for attempt in range(1, self._settings.print_retry_count + 1):
            hjob = None
            try:
                logger.info("RAW print attempt %d to Windows printer: %s", attempt, printer_name)
                hprinter = win32print.OpenPrinter(printer_name)
                try:
                    job_info = ("Label Print", None, "RAW")
                    hjob = win32print.StartDocPrinter(hprinter, 1, job_info)
                    logger.info(
                        "Windows spooler job started: printer=%s job_id=%s",
                        printer_name,
                        hjob,
                    )
                    try:
                        win32print.StartPagePrinter(hprinter)
                        win32print.WritePrinter(hprinter, prn_data.encode("latin-1"))
                        win32print.EndPagePrinter(hprinter)
                    finally:
                        win32print.EndDocPrinter(hprinter)
                finally:
                    win32print.ClosePrinter(hprinter)
                logger.info(
                    "RAW print succeeded: printer=%s job_id=%s attempt=%d",
                    printer_name,
                    hjob,
                    attempt,
                )
                return True, None
            except Exception as exc:
                logger.warning(
                    "RAW print failed: printer=%s job_id=%s attempt=%d error=%s",
                    printer_name,
                    hjob,
                    attempt,
                    exc,
                )
                if attempt < self._settings.print_retry_count:
                    time.sleep(self._settings.print_retry_delay_seconds)
                else:
                    logger.error(
                        "RAW print failed after retries: printer=%s job_id=%s error=%s",
                        printer_name,
                        hjob,
                        exc,
                    )
                    return False, str(exc)
        return False, "Max retries exceeded"
