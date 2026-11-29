from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from urllib.parse import urlparse


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes even for timezone-aware columns."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def to_unix(value: datetime | None) -> int | None:
    normalized = as_utc(value)
    return int(normalized.timestamp()) if normalized else None


def add_months(value: datetime, months: int) -> datetime:
    normalized = as_utc(value) or utcnow()
    month_index = normalized.month - 1 + months
    year = normalized.year + month_index // 12
    month = month_index % 12 + 1
    day = min(normalized.day, calendar.monthrange(year, month)[1])
    return normalized.replace(year=year, month=month, day=day)


def parse_date_end(value: date) -> datetime:
    """End of day UTC for date-only API input."""
    return datetime(value.year, value.month, value.day, 23, 59, 59, tzinfo=timezone.utc)


def is_http_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except ValueError:
        return False


def stream_extension(stream_url: str) -> str:
    path = urlparse(stream_url).path.lower()
    for extension in (".m3u8", ".mp4", ".mkv", ".avi", ".flv", ".ts"):
        if path.endswith(extension):
            return extension.lstrip(".")
    return "ts"


def truncate(value: str | None, length: int) -> str | None:
    if value is None:
        return None
    return value[:length]
