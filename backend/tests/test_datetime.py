from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import Column, DateTime, MetaData, Table
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

from app.db.types import UTCDateTime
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


def test_datetime_six_precision_survives_utc_normalization() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    aware_value = datetime(2026, 12, 11, 21, 30, 12, 123456, tzinfo=offset)
    expected = datetime(2026, 12, 11, 16, 0, 12, 123456, tzinfo=timezone.utc)

    assert to_utc(aware_value) == expected
    assert from_db_utc(expected.replace(tzinfo=None)) == expected


def test_utc_datetime_type_normalizes_at_persistence_boundary_and_keeps_fsp_six() -> None:
    value = datetime(
        2026,
        12,
        11,
        21,
        30,
        12,
        123456,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )
    expected_naive_utc = datetime(2026, 12, 11, 16, 0, 12, 123456)
    utc_type = UTCDateTime(fsp=6)
    dialect = mysql.dialect()

    bound_value = utc_type.process_bind_param(value, dialect)
    restored_value = utc_type.process_result_value(expected_naive_utc, dialect)

    assert bound_value == expected_naive_utc
    assert bound_value.tzinfo is None
    assert restored_value == expected_naive_utc.replace(tzinfo=timezone.utc)
    assert restored_value.microsecond == 123456
    assert utc_type.compile(dialect=dialect) == "DATETIME(6)"
    assert UTCDateTime().compile(dialect=dialect) == DateTime(timezone=True).compile(
        dialect=dialect
    )


def test_gameplay_timestamp_mapping_compiles_to_mysql_datetime_six() -> None:
    gameplay_timestamps = Table(
        "gameplay_timestamp_mapping",
        MetaData(),
        Column("deadline_at", UTCDateTime(fsp=6), nullable=False),
        Column("completed_at", UTCDateTime(fsp=6), nullable=True),
    )

    ddl = str(CreateTable(gameplay_timestamps).compile(dialect=mysql.dialect()))

    assert "deadline_at DATETIME(6) NOT NULL" in ddl
    assert "completed_at DATETIME(6)" in ddl


def test_utc_datetime_type_rejects_naive_application_values() -> None:
    with pytest.raises(ValueError, match="Naive datetime"):
        UTCDateTime().process_bind_param(datetime(2026, 12, 11, 16, 0), mysql.dialect())


def test_to_local_timezone_converts_without_changing_utc_source() -> None:
    utc_dt = datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)
    local_dt = to_local_timezone(utc_dt, "Asia/Kolkata")

    assert local_dt.hour == 21
    assert local_dt.minute == 30
    assert utc_dt.tzinfo is timezone.utc

