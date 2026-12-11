from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo

from app.core.config import settings


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_aware(dt: datetime) -> datetime:
    """Validate that a datetime is timezone-aware."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Naive datetime is not allowed; a timezone-aware datetime is required.")
    return dt


def to_utc(dt: datetime) -> datetime:
    """Convert a timezone-aware datetime to UTC."""
    aware_dt = ensure_aware(dt)
    return aware_dt.astimezone(timezone.utc)


def from_db_utc(dt: datetime) -> datetime:
    """Normalize a datetime returned from MySQL to timezone-aware UTC.

    MySQL DATETIME columns do not store timezone offsets and drivers return
    naive datetime instances for UTC values stored in the database.
    """
    if dt.tzinfo is None or dt.utcoffset() is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_local_timezone(dt: datetime, tz: str | tzinfo | None = None) -> datetime:
    """Convert a timezone-aware datetime to campus-local timezone for display."""
    if isinstance(tz, tzinfo):
        target_tz: tzinfo = tz
    else:
        target_tz = ZoneInfo(tz or settings.CAMPUS_TIMEZONE)
    return to_utc(dt).astimezone(target_tz)
