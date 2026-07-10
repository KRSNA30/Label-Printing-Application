"""Audit log Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AuditLogFilter(BaseModel):
    date_from: datetime | None = None
    date_to: datetime | None = None
    username: str | None = None
    event_type: str | None = None
    success: bool | None = None
    printer_name: str | None = None
    search: str | None = None
    limit: int = Field(default=1000, le=10000)


class AuditLogEntry(BaseModel):
    id: int
    username: str
    event_type: str
    event_description: str
    success: bool
    printer_name: str | None = None
    details_json: str | None = None
    timestamp: datetime

    model_config = {"from_attributes": True}
