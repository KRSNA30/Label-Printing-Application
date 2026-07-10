"""Printing Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PrintJobResponse(BaseModel):
    job_id: int
    status: str
    total_records: int
    printed_count: int
    printer_name: str | None
    message: str = ""


class PrintStatusResponse(BaseModel):
    job_id: int
    status: str
    current_record: int
    total_records: int
    current_prn: str | None = None
    printer_name: str | None = None
    records_printed: int = 0
    remaining_records: int = 0
    is_ready: bool = False


class PrintHistoryEntry(BaseModel):
    id: int
    record_number: int
    printer_name: str
    status: str
    prn_payload: str
    error_message: str | None = None
    timestamp: datetime

    model_config = {"from_attributes": True}
