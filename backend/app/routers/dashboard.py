from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AccessLog, AdminUser, Bouquet, Category, Channel, Client
from ..schemas import DashboardStats
from ..serializers import client_summary_dict, log_dict
from ..services.stream import connection_manager
from ..utils import utcnow

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def system_info_dict() -> dict:
    return {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "stream_mode": settings.stream_mode,
        "public_base_url": settings.public_base_url,
        "timezone": settings.timezone,
        "strict_connection_limit": settings.stream_mode == "proxy",
        "database": "postgresql" if settings.database_url.startswith("postgres") else "sqlite",
    }


@router.get("/stats", response_model=DashboardStats)
def stats(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> DashboardStats:
    now = utcnow()
    last_24h = now - timedelta(hours=24)
    next_week = now + timedelta(days=7)

    channels_total = db.scalar(select(func.count(Channel.id))) or 0
    channels_active = (
        db.scalar(select(func.count(Channel.id)).where(Channel.is_active.is_(True))) or 0
    )
    categories_total = db.scalar(select(func.count(Category.id))) or 0
    bouquets_total = db.scalar(select(func.count(Bouquet.id))) or 0
    clients_total = db.scalar(select(func.count(Client.id))) or 0
    clients_active = (
        db.scalar(
            select(func.count(Client.id)).where(
                Client.is_active.is_(True), Client.expires_at > now
            )
        )
        or 0
    )
    clients_expired = (
        db.scalar(
            select(func.count(Client.id)).where(
                Client.is_active.is_(True), Client.expires_at <= now
            )
        )
        or 0
    )
    clients_disabled = (
        db.scalar(select(func.count(Client.id)).where(Client.is_active.is_(False))) or 0
    )
    streams_24h = (
        db.scalar(
            select(func.count(AccessLog.id)).where(
                AccessLog.event == "stream",
                AccessLog.success.is_(True),
                AccessLog.created_at >= last_24h,
            )
        )
        or 0
    )
    logins_24h = (
        db.scalar(
            select(func.count(AccessLog.id)).where(
                AccessLog.event == "login",
                AccessLog.success.is_(True),
                AccessLog.created_at >= last_24h,
            )
        )
        or 0
    )

    category_rows = db.execute(
        select(Category.name, func.count(Channel.id))
        .outerjoin(Channel, Channel.category_id == Category.id)
        .group_by(Category.id, Category.name)
        .order_by(func.count(Channel.id).desc(), Category.sort_order)
        .limit(8)
    ).all()
    category_breakdown = [{"name": name, "count": count} for name, count in category_rows]

    recent_logs = [
        log_dict(entry)
        for entry in db.scalars(
            select(AccessLog).order_by(AccessLog.created_at.desc(), AccessLog.id.desc()).limit(8)
        )
    ]

    expiring_clients = [
        client_summary_dict(client)
        for client in db.scalars(
            select(Client)
            .where(
                Client.is_active.is_(True),
                Client.expires_at > now,
                Client.expires_at <= next_week,
            )
            .order_by(Client.expires_at)
            .limit(6)
        )
    ]

    return DashboardStats(
        channels_total=channels_total,
        channels_active=channels_active,
        categories_total=categories_total,
        bouquets_total=bouquets_total,
        clients_total=clients_total,
        clients_active=clients_active,
        clients_expired=clients_expired,
        clients_disabled=clients_disabled,
        connections_now=connection_manager.total(),
        streams_24h=streams_24h,
        logins_24h=logins_24h,
        category_breakdown=category_breakdown,
        recent_logs=recent_logs,
        expiring_clients=expiring_clients,
        system=system_info_dict(),
    )
