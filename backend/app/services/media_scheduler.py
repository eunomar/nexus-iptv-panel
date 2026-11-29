from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from ..database import SessionLocal
from ..models import MediaSource
from ..utils import utcnow
from .media_sync import sync_media_source

logger = logging.getLogger(__name__)


def claim_due_media_sources(limit: int = 5) -> list[int]:
    """Mark due URL sources as syncing and reserve their next run time."""
    now = utcnow()
    with SessionLocal() as db:
        sources = list(
            db.scalars(
                select(MediaSource)
                .where(
                    MediaSource.auto_sync_enabled.is_(True),
                    MediaSource.source_type == "url",
                    MediaSource.is_active.is_(True),
                    MediaSource.last_sync_status != "syncing",
                    MediaSource.next_sync_at.is_not(None),
                    MediaSource.next_sync_at <= now,
                )
                .order_by(MediaSource.next_sync_at)
                .limit(limit)
            )
        )
        claimed: list[int] = []
        for source in sources:
            source.last_sync_status = "syncing"
            source.last_sync_started_at = now
            source.last_sync_error = None
            source.next_sync_at = now + timedelta(
                minutes=max(5, source.sync_interval_minutes or 360)
            )
            claimed.append(source.id)
        if claimed:
            db.commit()
            logger.info("Scheduled media sources claimed: %s", claimed)
        return claimed


async def media_scheduler_loop() -> None:
    while True:
        try:
            due = await asyncio.to_thread(claim_due_media_sources)
            for source_id in due:
                logger.info("Starting scheduled sync for media source %s", source_id)
                await asyncio.to_thread(sync_media_source, source_id)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            logger.exception("Media scheduler iteration failed")
        await asyncio.sleep(30)
