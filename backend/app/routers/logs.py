from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AccessLog, AdminUser
from ..schemas import AccessLogPage, MessageResponse
from ..serializers import log_dict
from ..utils import utcnow

router = APIRouter(prefix="/api/logs", tags=["Logs"])


@router.get("", response_model=AccessLogPage)
def list_logs(
    event: str | None = Query(default=None, max_length=32),
    success: bool | None = Query(default=None),
    client_id: int | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=200),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AccessLogPage:
    conditions = []
    if event:
        conditions.append(AccessLog.event == event)
    if success is not None:
        conditions.append(AccessLog.success.is_(success))
    if client_id is not None:
        conditions.append(AccessLog.client_id == client_id)
    if search:
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                AccessLog.username_snapshot.ilike(term),
                AccessLog.ip_address.ilike(term),
                AccessLog.channel_name.ilike(term),
            )
        )

    total = db.scalar(select(func.count(AccessLog.id)).where(*conditions)) or 0
    entries = list(
        db.scalars(
            select(AccessLog)
            .where(*conditions)
            .order_by(AccessLog.created_at.desc(), AccessLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return AccessLogPage(
        items=[log_dict(entry) for entry in entries],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.delete("", response_model=MessageResponse)
def clear_all_logs(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    deleted = db.query(AccessLog).delete(synchronize_session=False)
    db.commit()
    return MessageResponse(message=f"{deleted} registro(s) removidos")


@router.delete("/cleanup", response_model=MessageResponse)
def cleanup_logs(
    older_than_days: int = Query(default=30, ge=1, le=3650),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    cutoff = utcnow() - timedelta(days=older_than_days)
    deleted = (
        db.query(AccessLog)
        .filter(AccessLog.created_at < cutoff)
        .delete(synchronize_session=False)
    )
    db.commit()
    return MessageResponse(message=f"{deleted} registro(s) antigos removidos")
