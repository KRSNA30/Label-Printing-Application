"""Validation Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ValidationErrorRow(BaseModel):
    row_number: int
    column_name: str
    cell_value: str | None = None
    error_description: str


class ValidationSummary(BaseModel):
    upload_id: int
    total_rows: int
    passed_rows: int
    failed_rows: int
    status: str
    errors: list[ValidationErrorRow] = Field(default_factory=list)
