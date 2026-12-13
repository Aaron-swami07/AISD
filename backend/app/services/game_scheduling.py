from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.models.game_slot import CollegeTimeSlot
from app.utils.datetime import to_utc


def actual_playing_interval(slot: CollegeTimeSlot, extension_minutes: int) -> tuple[datetime, datetime]:
    """Return the actual half-open game interval; reserved-slot duration is separate."""
    if extension_minutes not in {0, 15, 30, 45}:
        raise ValueError("Unsupported extension duration.")
    local = datetime.combine(slot.campus_date, slot.start_time, ZoneInfo(settings.CAMPUS_TIMEZONE))
    start = local.astimezone(timezone.utc)
    base = datetime.combine(slot.campus_date, slot.end_time) - datetime.combine(slot.campus_date, slot.start_time)
    return start, start + base + timedelta(minutes=extension_minutes)


def slots_to_reserve(
    candidate_slots: list[CollegeTimeSlot], extension_minutes: int
) -> list[CollegeTimeSlot]:
    """Choose the base slot and, for any extension, its contiguous successor."""
    if extension_minutes not in {0, 15, 30, 45}:
        raise ValueError("Unsupported extension duration.")
    if not candidate_slots:
        raise ValueError("The base slot is unavailable.")
    base = candidate_slots[0]
    if extension_minutes == 0:
        return [base]
    if len(candidate_slots) < 2 or candidate_slots[1].start_time != base.end_time:
        raise ValueError("An extension requires the immediately following contiguous slot.")
    return [base, candidate_slots[1]]


def intervals_overlap(first_start: datetime, first_end: datetime, second_start: datetime, second_end: datetime) -> bool:
    """Half-open intervals that meet exactly at an endpoint are non-overlapping."""
    first_start, first_end = to_utc(first_start), to_utc(first_end)
    second_start, second_end = to_utc(second_start), to_utc(second_end)
    return first_start < second_end and second_start < first_end
