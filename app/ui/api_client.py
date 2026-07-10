"""HTTP client for internal FastAPI service."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import httpx

from config.settings import get_settings

logger = logging.getLogger(__name__)


def _extract_error(response: httpx.Response) -> str:
    try:
        data = response.json()
    except Exception:
        return response.text or f"Request failed ({response.status_code})"

    detail = data.get("detail")
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list):
        messages = []
        for item in detail:
            if isinstance(item, dict):
                msg = item.get("msg", "")
                loc = item.get("loc", [])
                field = loc[-1] if loc else ""
                messages.append(f"{field}: {msg}" if field else msg)
            else:
                messages.append(str(item))
        return "; ".join(messages) if messages else "Validation failed"
    if isinstance(data.get("message"), str):
        return data["message"]
    return "Request failed"


class ApiClient:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._base = self._settings.api_base_url
        self._client = httpx.Client(base_url=self._base, timeout=60.0)

    def close(self) -> None:
        self._client.close()

    def _post_json(self, path: str, payload: dict) -> dict[str, Any]:
        r = self._client.post(path, json=payload)
        if r.status_code >= 400:
            return {"success": False, "message": _extract_error(r)}
        return r.json()

    def health(self) -> dict:
        r = self._client.get("/health")
        r.raise_for_status()
        return r.json()

    def login(self, username: str, password: str) -> dict:
        return self._post_json("/auth/login", {"username": username, "password": password})

    def logout(self) -> dict:
        r = self._client.post("/auth/logout")
        if r.status_code >= 400:
            return {"success": False, "message": _extract_error(r)}
        return r.json()

    def setup_admin(self, username: str, password: str) -> dict:
        return self._post_json(
            "/auth/setup-admin", {"username": username, "password": password}
        )

    def me(self) -> dict:
        r = self._client.get("/auth/me")
        r.raise_for_status()
        return r.json()

    def upload_file(self, file_path: str) -> dict:
        path = Path(file_path)
        with path.open("rb") as f:
            r = self._client.post(
                "/upload",
                files={"file": (path.name, f, "application/octet-stream")},
            )
        if r.status_code == 401:
            return {"error": "Login First", "status_code": 401}
        r.raise_for_status()
        return r.json()

    def validate(self, upload_id: int) -> dict:
        r = self._client.post(f"/validate/{upload_id}")
        if r.status_code == 401:
            return {"error": "Login First", "status_code": 401}
        r.raise_for_status()
        return r.json()

    def print_ready(self, upload_id: int) -> dict:
        r = self._client.get(f"/print/ready/{upload_id}")
        r.raise_for_status()
        return r.json()

    def start_print(self, upload_id: int) -> dict:
        r = self._client.post(f"/print/start/{upload_id}")
        if r.status_code == 401:
            return {"error": "Login First", "status_code": 401}
        r.raise_for_status()
        return r.json()

    def print_status(self, job_id: int) -> dict:
        r = self._client.get(f"/print/status/{job_id}")
        r.raise_for_status()
        return r.json()

    def default_printer(self) -> dict:
        r = self._client.get("/printer/default")
        r.raise_for_status()
        return r.json()

    def list_users(self) -> list[dict]:
        r = self._client.get("/users")
        if r.status_code == 401:
            return []
        if r.status_code >= 400:
            raise RuntimeError(_extract_error(r))
        return r.json()

    def create_user(self, username: str, password: str, role_name: str = "standard") -> dict:
        result = self._post_json(
            "/users",
            {"username": username, "password": password, "role_name": role_name},
        )
        if result.get("success") is False or "id" not in result:
            raise ValueError(result.get("message", "Failed to create user"))
        return result

    def disable_user(self, user_id: int) -> dict:
        r = self._client.post(f"/users/{user_id}/disable")
        if r.status_code >= 400:
            raise ValueError(_extract_error(r))
        return r.json()

    def enable_user(self, user_id: int) -> dict:
        r = self._client.post(f"/users/{user_id}/enable")
        if r.status_code >= 400:
            raise ValueError(_extract_error(r))
        return r.json()

    def unlock_user(self, user_id: int) -> dict:
        r = self._client.post(f"/users/{user_id}/unlock")
        if r.status_code >= 400:
            raise ValueError(_extract_error(r))
        return r.json()

    def reset_user_password(self, user_id: int, new_password: str) -> dict:
        result = self._post_json(
            "/users/reset-password",
            {"user_id": user_id, "new_password": new_password},
        )
        if result.get("success") is False:
            raise ValueError(result.get("message", "Failed to reset password"))
        return result

    def change_own_password(self, current_password: str, new_password: str) -> dict:
        return self._post_json(
            "/auth/change-password",
            {"current_password": current_password, "new_password": new_password},
        )

    def query_logs(self, filters: dict) -> list[dict]:
        r = self._client.post("/audit/logs", json=filters)
        if r.status_code == 401:
            return []
        if r.status_code >= 400:
            raise RuntimeError(_extract_error(r))
        return r.json()
