"""Phase 8: File validation engine."""

from __future__ import annotations

import logging
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.auth.session import UserContext
from app.database.models import Upload, ValidationResult
from app.schemas.validation import ValidationErrorRow, ValidationSummary
from app.services.audit_service import AuditService, EVENT_TYPES
from app.services.prn_generator import extract_pc_value

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".xlsx", ".xls", ".csv"}
MIN_PC_LENGTH = 15
MAX_PC_LENGTH = 16
PC_COL_NAMES = ("pc", "PC", "pc_value", "PC Value", "pc001", "PC001", "pc_001")
PRN_PATTERN = re.compile(r"^\{[A-Z0-9]+;.*\}$", re.IGNORECASE)


class ValidationService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._audit = AuditService(session)

    def save_upload(
        self, actor: UserContext, source_path: str, uploads_dir: Path
    ) -> Upload:
        src = Path(source_path)
        ext = src.suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"File type '{ext}' not allowed. Use .xlsx, .xls, or .csv")

        uploads_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        dest = uploads_dir / f"{timestamp}_{src.name}"
        shutil.copy2(src, dest)

        upload = Upload(
            user_id=actor.user_id,
            filename=src.name,
            file_path=str(dest),
            file_type=ext.lstrip("."),
            validation_status="pending",
        )
        self._session.add(upload)
        self._session.flush()

        self._audit.log(
            user_id=actor.user_id,
            username=actor.username,
            event_type=EVENT_TYPES["FILE_UPLOAD"],
            description=f"File uploaded: {src.name}",
            details={"upload_id": upload.id, "file_type": ext},
        )
        return upload

    def validate_upload(self, actor: UserContext, upload_id: int) -> ValidationSummary:
        upload = self._session.get(Upload, upload_id)
        if upload is None:
            raise ValueError("Upload not found")

        df = self._load_dataframe(upload.file_path, upload.file_type)
        errors: list[ValidationErrorRow] = []
        seen_pc: dict[str, int] = {}

        pc_col = self._resolve_columns(df.columns.tolist())

        total_rows = len(df)
        for idx, row in df.iterrows():
            row_num = int(idx) + 2  # 1-based + header row

            pc_val = self._get_cell(row, pc_col)

            row_errors = self._validate_row(row_num, pc_col, pc_val)
            errors.extend(row_errors)

            if pc_val and not any(e.column_name == pc_col and e.row_number == row_num for e in row_errors):
                key = extract_pc_value(str(pc_val)) or str(pc_val).strip()
                if key in seen_pc:
                    errors.append(
                        ValidationErrorRow(
                            row_number=row_num,
                            column_name=pc_col,
                            cell_value=key,
                            error_description=f"Duplicate record (first seen row {seen_pc[key]})",
                        )
                    )
                else:
                    seen_pc[key] = row_num

        failed_rows = len({e.row_number for e in errors})
        passed_rows = total_rows - failed_rows
        status = "passed" if failed_rows == 0 and total_rows > 0 else "failed"

        self._session.query(ValidationResult).filter(
            ValidationResult.upload_id == upload_id
        ).delete()

        for err in errors:
            self._session.add(
                ValidationResult(
                    upload_id=upload_id,
                    row_number=err.row_number,
                    column_name=err.column_name,
                    cell_value=err.cell_value,
                    error_description=err.error_description,
                )
            )

        upload.total_rows = total_rows
        upload.passed_rows = passed_rows
        upload.failed_rows = failed_rows
        upload.validation_status = status

        if errors:
            self._audit.log(
                user_id=actor.user_id,
                username=actor.username,
                event_type=EVENT_TYPES["VALIDATION_ERROR"],
                description=f"Validation failed for {upload.filename}: {failed_rows} rows with errors",
                success=False,
                details={"upload_id": upload_id, "error_count": len(errors)},
            )

        self._session.flush()

        return ValidationSummary(
            upload_id=upload_id,
            total_rows=total_rows,
            passed_rows=passed_rows,
            failed_rows=failed_rows,
            status=status,
            errors=errors,
        )

    def _load_dataframe(self, file_path: str, file_type: str) -> pd.DataFrame:
        path = Path(file_path)
        if file_type == "csv":
            try:
                df = pd.read_csv(path, dtype=str, encoding="utf-8").fillna("")
            except (UnicodeDecodeError, pd.errors.ParserError):
                df = pd.read_csv(path, dtype=str, encoding="latin1").fillna("")
        else:
            df = pd.read_excel(path, dtype=str, engine="openpyxl").fillna("")
        
        if df.empty and len(df.columns) == 1:
            first_column = str(df.columns[0]).strip()
            if first_column and first_column.lower().replace(" ", "_") not in {
                name.lower().replace(" ", "_") for name in PC_COL_NAMES
            }:
                # If only one column and it's not a known header, it might be data without header
                return pd.DataFrame({"PC": [first_column]})
        return df

    def _resolve_columns(self, columns: list[str]) -> str:
        col_map = {c.lower().replace(" ", "_"): c for c in columns}

        pc_col = None
        for name in PC_COL_NAMES:
            key = name.lower().replace(" ", "_")
            if key in col_map:
                pc_col = col_map[key]
                break

        if pc_col is None:
            for c in columns:
                if "pc" in c.lower():
                    pc_col = c
                    break

        if pc_col is None:
            pc_col = columns[0] if columns else "PC"

        return pc_col

    def _get_cell(self, row: pd.Series, col: str) -> str:
        if col not in row.index:
            return ""
        val = row[col]
        return str(val).strip() if pd.notna(val) else ""

    def _validate_row(
        self,
        row_num: int,
        pc_col: str,
        pc_val: str,
    ) -> list[ValidationErrorRow]:
        errors: list[ValidationErrorRow] = []

        if not pc_val:
            errors.append(
                ValidationErrorRow(
                    row_number=row_num,
                    column_name=pc_col,
                    cell_value=None,
                    error_description="Value Missing",
                )
            )
        else:
            extracted = extract_pc_value(pc_val)
            if extracted is None:
                errors.append(
                    ValidationErrorRow(
                        row_number=row_num,
                        column_name=pc_col,
                        cell_value=pc_val,
                        error_description="Invalid PRN formatting",
                    )
                )
            elif not self._is_valid_pc_value(extracted):
                errors.append(
                    ValidationErrorRow(
                        row_number=row_num,
                        column_name=pc_col,
                        cell_value=extracted,
                        error_description=(
                            f"Invalid value: must be {MIN_PC_LENGTH}-{MAX_PC_LENGTH} characters"
                        ),
                    )
                )

        return errors

    def _is_valid_pc_value(self, value: str) -> bool:
        if not MIN_PC_LENGTH <= len(value) <= MAX_PC_LENGTH:
            return False
        if re.search(r"[^\w\-]", value):
            return False
        return True

    def _is_valid_qr_source(self, value: str) -> bool:
        return self._is_valid_pc_value(value)
