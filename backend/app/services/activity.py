from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from ..models import AccessLog, Channel, Client
from ..utils import truncate, utcnow


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first[:64]
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def record_access(
    db: Session,
    *,
    event: str,
    request: Request,
    success: bool = True,
    username: str | None = None,
    client: Client | None = None,
    channel: Channel | None = None,
    content_name: str | None = None,
    detail: str | None = None,
    commit: bool = True,
) -> AccessLog:
    entry = AccessLog(
        client_id=client.id if client else None,
        username_snapshot=(client.username if client else username),
        event=event,
        success=success,
        ip_address=client_ip(request),
        user_agent=truncate(request.headers.get("user-agent"), 512),
        channel_id=channel.id if channel else None,
        channel_name=channel.name if channel else content_name,
        detail=truncate(detail, 2000),
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


def touch_client(db: Session, client: Client, commit: bool = True) -> None:
    client.last_seen_at = utcnow()
    db.add(client)
    if commit:
        db.commit()
