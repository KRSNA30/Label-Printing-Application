"""Direct service interface for the UI — replaces internal REST API communication."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.auth.session import get_session_manager
from app.database.engine import get_db
from app.schemas.auth import ChangeOwnPasswordRequest, CreateAdminRequest, CreateUserRequest, LoginRequest, ResetPasswordRequest
from app.schemas.audit import AuditLogFilter
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.print_service import PrintService
from app.services.user_service import UserService
from app.services.validation_service import ValidationService
from config.settings import get_settings

logger = logging.getLogger(__name__)

class LocalService:
    """Provides direct access to application services for the PyQt6 UI."""

    def __init__(self) -> None:
        self._settings = get_settings()

    def health(self) -> dict:
        return {"status": "ok", "version": self._settings.app_version}

    def login(self, username: str, password: str) -> dict:
        with get_db() as db:
            result = AuthService(db).login(LoginRequest(username=username, password=password))
            return result.model_dump()

    def logout(self) -> dict:
        with get_db() as db:
            success = AuthService(db).logout()
            return {"success": success, "message": "Logged out" if success else "Not logged in"}

    def setup_admin(self, username: str, password: str) -> dict:
        with get_db() as db:
            result = AuthService(db).create_first_admin(CreateAdminRequest(username=username, password=password))
            return result.model_dump()

    def me(self) -> dict:
        user = get_session_manager().current_user
        if not user:
            return {}
        return {
            "username": user.username,
            "role": user.role_name,
            "permissions": user.permissions,
            "is_bootstrap": user.is_bootstrap,
        }

    def upload_file(self, file_path: str) -> dict:
        user = get_session_manager().current_user
        if not user:
            return {"error": "Login First"}

        path = Path(file_path)
        ext = path.suffix.lower()
        if ext not in {".xlsx", ".xls", ".csv"}:
            raise ValueError(f"File type '{ext}' not allowed")

        uploads_dir = self._settings.data_dir / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)

        with get_db() as db:
            upload = ValidationService(db).save_upload(user, file_path, uploads_dir)
            return {"upload_id": upload.id, "filename": upload.filename}

    def validate(self, upload_id: int) -> dict:
        user = get_session_manager().current_user
        if not user:
             return {"error": "Login First"}
        with get_db() as db:
            result = ValidationService(db).validate_upload(user, upload_id)
            return result.model_dump()

    def print_ready(self, upload_id: int) -> dict:
        with get_db() as db:
            ready = PrintService(db).check_print_ready(upload_id)
            printer = PrintService(db).get_default_printer()
            return {"ready": ready, "printer": printer}

    def start_print(self, upload_id: int) -> dict:
        user = get_session_manager().current_user
        if not user:
            raise ValueError("Unauthorized")
        with get_db() as db:
            result = PrintService(db).create_print_job(user, upload_id)
            return result.model_dump()

    def print_status(self, job_id: int) -> dict:
        with get_db() as db:
            result = PrintService(db).get_job_status(job_id)
            return result.model_dump()

    def default_printer(self) -> dict:
        with get_db() as db:
            name = PrintService(db).get_default_printer()
            available = PrintService(db).is_printer_available(name)
            return {"printer": name, "available": available}

    def list_users(self) -> list[dict]:
        user = get_session_manager().current_user
        if not user: return []
        with get_db() as db:
            users = UserService(db).list_users(user)
            return [u.model_dump() for u in users]

    def create_user(self, username: str, password: str, role_name: str = "standard") -> dict:
        user = get_session_manager().current_user
        if not user: raise PermissionError("Login First")
        with get_db() as db:
            result = UserService(db).create_user(user, CreateUserRequest(username=username, password=password, role_name=role_name))
            return result.model_dump()

    def disable_user(self, user_id: int) -> None:
        user = get_session_manager().current_user
        if not user: return
        with get_db() as db:
            UserService(db).disable_user(user, user_id)

    def enable_user(self, user_id: int) -> None:
        user = get_session_manager().current_user
        if not user: return
        with get_db() as db:
            UserService(db).enable_user(user, user_id)

    def delete_user(self, user_id: int) -> None:
        user = get_session_manager().current_user
        if not user: return
        with get_db() as db:
            UserService(db).delete_user(user, user_id)

    def reset_user_password(self, user_id: int, new_password: str) -> None:
        user = get_session_manager().current_user
        if not user: return
        with get_db() as db:
            UserService(db).reset_password(user, ResetPasswordRequest(user_id=user_id, new_password=new_password))

    def change_own_password(self, current_password: str, new_password: str) -> dict:
        user = get_session_manager().current_user
        if not user: return {"success": False}
        with get_db() as db:
            UserService(db).change_own_password(user, ChangeOwnPasswordRequest(current_password=current_password, new_password=new_password))
            return {"success": True}

    def query_logs(self, filters: dict) -> list[dict]:
        user = get_session_manager().current_user
        if not user: return []
        with get_db() as db:
            logs = AuditService(db).query_for_user(user, AuditLogFilter(**filters))
            return [log.model_dump() for log in logs]

    def export_logs(self, filters: dict, output_path: str, format: str = "csv") -> None:
        user = get_session_manager().current_user
        if not user: return
        with get_db() as db:
            if format == "csv":
                AuditService(db).export_csv(user, AuditLogFilter(**filters), output_path)
            else:
                AuditService(db).export_excel(user, AuditLogFilter(**filters), output_path)
