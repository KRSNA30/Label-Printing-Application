"""Application configuration."""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LABEL_APP_", env_file=".env", extra="ignore")

    app_name: str = "Label Print Application"
    app_version: str = "1.0.0"
    data_dir: Path = Path(os.environ.get("LABEL_APP_DATA_DIR", str(_default_data_dir())))
    database_filename: str = "application.db"
    log_level: str = "INFO"
    log_dir_name: str = "logs"
    max_login_attempts: int = 5
    lockout_minutes: int = 15
    session_timeout_minutes: int = 480
    print_retry_count: int = 3
    print_retry_delay_seconds: float = 2.0

    # Bootstrap credentials
    bootstrap_username: str = "Auth"
    bootstrap_password: str = "Auth@123"

    @property
    def database_path(self) -> Path:
        return self.data_dir / self.database_filename

    @property
    def log_dir(self) -> Path:
        return self.data_dir / self.log_dir_name


@lru_cache
def get_settings() -> Settings:
    return Settings()
