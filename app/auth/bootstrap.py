"""Bootstrap user lifecycle management."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Role, SystemSetting, User

logger = logging.getLogger(__name__)


def is_bootstrap_disabled(session: Session) -> bool:
    """Bootstrap user is now permanently available."""
    return False


def is_first_admin_created(session: Session) -> bool:
    setting = session.scalar(select(SystemSetting).where(SystemSetting.key == "first_admin_created"))
    return setting is not None and setting.value.lower() == "true"


def disable_bootstrap_user(session: Session) -> None:
    """Neutered: Bootstrap user is no longer disabled."""
    for key, value in [("bootstrap_disabled", "false"), ("first_admin_created", "true")]:
        setting = session.scalar(select(SystemSetting).where(SystemSetting.key == key))
        if setting:
            setting.value = value
            setting.updated_at = datetime.now(timezone.utc)

    session.commit()
    logger.info("Bootstrap status updated (user remains active)")
