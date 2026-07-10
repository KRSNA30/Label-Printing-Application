"""FastAPI internal service layer."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db_session, require_any_permission, require_permission
from app.auth.session import UserContext
from app.schemas.audit import AuditLogEntry, AuditLogFilter
from app.schemas.auth import (
    ChangeOwnPasswordRequest,
    CreateAdminRequest,
    CreateUserRequest,
    LoginRequest,
    LoginResponse,
    ResetPasswordRequest,
    UserResponse,
)
from app.schemas.printing import PrintJobResponse, PrintStatusResponse
from app.schemas.validation import ValidationSummary
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.print_service import PrintService
from app.services.user_service import UserService
from app.services.validation_service import ValidationService
from config.settings import get_settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=settings.app_version, docs_url="/docs")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": settings.app_version}

    @app.post("/auth/login", response_model=LoginResponse)
    def login(request: LoginRequest, db: Session = Depends(get_db_session)) -> LoginResponse:
        return AuthService(db).login(request)

    @app.post("/auth/logout")
    def logout(db: Session = Depends(get_db_session)) -> dict:
        if not AuthService(db).logout():
            return {"success": False, "message": "Please log in first."}
        return {"success": True, "message": "Logged out"}

    @app.post("/auth/setup-admin", response_model=LoginResponse)
    def setup_admin(
        request: CreateAdminRequest, db: Session = Depends(get_db_session)
    ) -> LoginResponse:
        return AuthService(db).create_first_admin(request)

    @app.get("/auth/me")
    def me(user: UserContext = Depends(get_current_user)) -> dict:
        return {
            "username": user.username,
            "role": user.role_name,
            "permissions": user.permissions,
            "is_bootstrap": user.is_bootstrap,
        }

    @app.get("/users", response_model=list[UserResponse])
    def list_users(
        user: UserContext = Depends(get_current_user),
        db: Session = Depends(get_db_session),
    ) -> list[UserResponse]:
        try:
            return UserService(db).list_users(user)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/users", response_model=UserResponse)
    def create_user(
        request: CreateUserRequest,
        user: UserContext = Depends(get_current_user),
        db: Session = Depends(get_db_session),
    ) -> UserResponse:
        try:
            return UserService(db).create_user(user, request)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/users/{user_id}/disable")
    def disable_user(
        user_id: int,
        user: UserContext = Depends(require_permission("disable_user")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        try:
            UserService(db).disable_user(user, user_id)
            return {"success": True}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/users/reset-password")
    def reset_password(
        request: ResetPasswordRequest,
        user: UserContext = Depends(require_permission("reset_password")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        try:
            UserService(db).reset_password(user, request)
            return {"success": True}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/users/{user_id}/unlock")
    def unlock_user(
        user_id: int,
        user: UserContext = Depends(require_permission("unlock_account")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        try:
            UserService(db).unlock_account(user, user_id)
            return {"success": True}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/upload")
    def upload_file(
        file: UploadFile = File(...),
        user: UserContext = Depends(require_permission("upload_file")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        ext = Path(file.filename or "").suffix.lower()
        if ext not in {".xlsx", ".xls", ".csv"}:
            raise HTTPException(status_code=400, detail=f"File type '{ext}' not allowed")

        uploads_dir = settings.data_dir / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        dest = uploads_dir / file.filename
        content = file.file.read()
        dest.write_bytes(content)

        upload = ValidationService(db).save_upload(user, str(dest), uploads_dir)
        return {"upload_id": upload.id, "filename": upload.filename}

    @app.post("/validate/{upload_id}", response_model=ValidationSummary)
    def validate_file(
        upload_id: int,
        user: UserContext = Depends(require_permission("validate_file")),
        db: Session = Depends(get_db_session),
    ) -> ValidationSummary:
        return ValidationService(db).validate_upload(user, upload_id)

    @app.get("/print/ready/{upload_id}")
    def print_ready(upload_id: int, db: Session = Depends(get_db_session)) -> dict:
        ready = PrintService(db).check_print_ready(upload_id)
        printer = PrintService(db).get_default_printer()
        return {"ready": ready, "printer": printer}

    @app.post("/print/start/{upload_id}", response_model=PrintJobResponse)
    def start_print(
        upload_id: int,
        user: UserContext = Depends(require_permission("print_labels")),
        db: Session = Depends(get_db_session),
    ) -> PrintJobResponse:
        if user.is_bootstrap:
            raise HTTPException(status_code=403, detail="Bootstrap user cannot print")
        try:
            return PrintService(db).create_print_job(user, upload_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/print/status/{job_id}", response_model=PrintStatusResponse)
    def print_status(
        job_id: int,
        user: UserContext = Depends(get_current_user),
        db: Session = Depends(get_db_session),
    ) -> PrintStatusResponse:
        return PrintService(db).get_job_status(job_id)

    @app.post("/print/cancel")
    def cancel_print(
        user: UserContext = Depends(require_permission("print_labels")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        PrintService(db).cancel_print()
        return {"success": True}

    @app.get("/printer/default")
    def default_printer(db: Session = Depends(get_db_session)) -> dict:
        name = PrintService(db).get_default_printer()
        available = PrintService(db).is_printer_available(name)
        return {"printer": name, "available": available}

    @app.post("/users/{user_id}/enable")
    def enable_user(
        user_id: int,
        user: UserContext = Depends(require_permission("disable_user")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        try:
            UserService(db).enable_user(user, user_id)
            return {"success": True}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/auth/change-password")
    def change_own_password(
        request: ChangeOwnPasswordRequest,
        user: UserContext = Depends(require_permission("change_own_password")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        try:
            UserService(db).change_own_password(user, request)
            return {"success": True, "message": "Password changed successfully"}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/audit/logs", response_model=list[AuditLogEntry])
    def query_logs(
        filters: AuditLogFilter,
        user: UserContext = Depends(require_any_permission("view_logs", "view_own_logs")),
        db: Session = Depends(get_db_session),
    ) -> list[AuditLogEntry]:
        try:
            return AuditService(db).query_for_user(user, filters)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/audit/export/csv")
    def export_logs_csv(
        filters: AuditLogFilter,
        output_path: str,
        user: UserContext = Depends(require_permission("export_reports")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        AuditService(db).export_csv(user, filters, output_path)
        return {"success": True, "path": output_path}

    @app.post("/audit/export/excel")
    def export_logs_excel(
        filters: AuditLogFilter,
        output_path: str,
        user: UserContext = Depends(require_permission("export_reports")),
        db: Session = Depends(get_db_session),
    ) -> dict:
        AuditService(db).export_excel(user, filters, output_path)
        return {"success": True, "path": output_path}

    return app
