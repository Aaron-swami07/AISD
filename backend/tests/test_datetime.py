from datetime import datetime, timedelta, timezone

import pytest

from app.utils.datetime import ensure_aware, from_db_utc, to_local_timezone, to_utc, utc_now


def test_utc_now_returns_timezone_aware_utc() -> None:
    now = utc_now()
    assert now.tzinfo is timezone.utc
    assert now.utcoffset() == timedelta(0)


def test_to_utc_converts_aware_and_rejects_naive() -> None:
    plus_five_thirty = timezone(timedelta(hours=5, minutes=30))
    aware_dt = datetime(2026, 12, 11, 21, 30, tzinfo=plus_five_thirty)

    converted = to_utc(aware_dt)
    assert converted == datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)

    naive_dt = datetime(2026, 12, 11, 16, 0)
    with pytest.raises(ValueError, match="Naive datetime"):
        ensure_aware(naive_dt)
    with pytest.raises(ValueError, match="Naive datetime"):
        to_utc(naive_dt)


def test_from_db_utc_normalizes_naive_and_aware_datetimes() -> None:
    naive_db_dt = datetime(2026, 12, 11, 16, 0)
    assert from_db_utc(naive_db_dt) == datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)

    offset_dt = datetime(2026, 12, 11, 21, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    assert from_db_utc(offset_dt) == datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)


def test_to_local_timezone_converts_without_changing_utc_source() -> None:
    utc_dt = datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)
    local_dt = to_local_timezone(utc_dt, "Asia/Kolkata")

    assert local_dt.hour == 21
    assert local_dt.minute == 30
    assert utc_dt.tzinfo is timezone.utc

