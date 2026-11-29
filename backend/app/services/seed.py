from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AdminUser
from ..security import hash_password

logger = logging.getLogger(__name__)


def seed_admin(db: Session) -> None:
    if not settings.admin_seed_enabled:
        return

    admin_count = db.scalar(select(func.count(AdminUser.id))) or 0
    if admin_count > 0:
        return

    username = settings.admin_username.strip() or "admin"
    password = settings.admin_password
    if len(password) < 8:
        logger.warning("ADMIN_PASSWORD has fewer than 8 characters; update it after first login")

    admin = AdminUser(
        username=username,
        password_hash=hash_password(password),
        role="admin",
        full_name="Administrador",
    )
    db.add(admin)
    db.commit()
    logger.info("Initial admin user '%s' created", username)
    if settings.admin_password == "admin123":
        logger.warning("Default admin password in use. Change ADMIN_PASSWORD/SECRET_KEY before exposing the panel")
