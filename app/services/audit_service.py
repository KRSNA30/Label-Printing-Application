"""Phase 11: Audit logging service."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.auth.permissions import PermissionChecker
from app.auth.session import UserContext
from app.database.models import AuditLog
from app.schemas.audit import AuditLogEntry, AuditLogFilter

logger = logging.getLogger(__name__)

EVENT_TYPES = {
    "LOGIN": "login",
    "LOGOUT": "logout",
    "FAILED_LOGIN": "failed_login",
    "USER_CREATED": "user_creation",
    "USER_DELETED": "user_deletion",
    "USER_DISABLED": "user_disabled",
    "USER_ENABLED": "user_enabled",
    "PASSWORD_CHANGED": "password_changed",
    "PASSWORD_RESET": "password_reset",
    "FILE_UPLOAD": "file_upload",
    "VALIDATION_ERROR": "validation_error",
    "PRINT_START": "print_start",
    "PRINT_SUCCESS": "print_success",
    "PRINT_FAILURE": "print_failure",
}


class AuditService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._perms = PermissionChecker(session)

    def log(
        self,
        *,
        user_id: int | None,
        username: str,
        event_type: str,
        description: str,
        success: bool = True,
        printer_name: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            user_id=user_id,
            username=username,
            event_type=event_type,
            event_description=description,
            success=success,
            printer_name=printer_name,
            details_json=json.dumps(details) if details else None,
            timestamp=datetime.now(timezone.utc),
        )
        self._session.add(entry)
        self._session.flush()
        logger.info("Audit: [%s] %s - %s (success=%s)", event_type, username, description, success)
        return entry

    def query_for_user(self, actor: UserContext, filters: AuditLogFilter) -> list[AuditLogEntry]:
        """Query logs with role-based scoping enforced at the data layer."""
        if self._perms.can_view_all_logs(actor):
            return self._execute_query(filters)

        if self._perms.has_permission(actor, "view_own_logs"):
            scoped = filters.model_copy(update={"username": actor.username})
            return self._execute_query(scoped, enforce_username=actor.username)

        raise PermissionError("Not authorized to view logs")

    def query(self, filters: AuditLogFilter) -> list[AuditLogEntry]:
        return self._execute_query(filters)

    def _execute_query(
        self, filters: AuditLogFilter, *, enforce_username: str | None = None
    ) -> list[AuditLogEntry]:
        stmt = select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(filters.limit)
        conditions = []

        if enforce_username:
            conditions.append(AuditLog.username == enforce_username)
        elif filters.username:
            conditions.append(AuditLog.username.ilike(f"%{filters.username}%"))

        if filters.date_from:
            conditions.append(AuditLog.timestamp >= filters.date_from)
        if filters.date_to:
            conditions.append(AuditLog.timestamp <= filters.date_to)
        if filters.event_type:
            conditions.append(AuditLog.event_type == filters.event_type)
        if filters.success is not None:
            conditions.append(AuditLog.success == filters.success)
        if filters.printer_name:
            conditions.append(AuditLog.printer_name.ilike(f"%{filters.printer_name}%"))

        if filters.search:
            from sqlalchemy import or_
            term = f"%{filters.search}%"
            conditions.append(or_(
                AuditLog.username.ilike(term),
                AuditLog.event_type.ilike(term),
                AuditLog.event_description.ilike(term),
                AuditLog.printer_name.ilike(term)
            ))

        if conditions:
            stmt = stmt.where(and_(*conditions))
        rows = self._session.scalars(stmt).all()
        return [AuditLogEntry.model_validate(r) for r in rows]

    def export_to_dataframe(self, actor: UserContext, filters: AuditLogFilter) -> pd.DataFrame:
        entries = self.query_for_user(actor, filters)
        return pd.DataFrame([e.model_dump() for e in entries])

    def export_csv(self, actor: UserContext, filters: AuditLogFilter, path: str) -> None:
        df = self.export_to_dataframe(actor, filters)
        df.to_csv(path, index=False)

    def export_excel(self, actor: UserContext, filters: AuditLogFilter, path: str) -> None:
        df = self.export_to_dataframe(actor, filters)
        df.to_excel(path, index=False, engine="openpyxl")
