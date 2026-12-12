from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.dialects import mysql
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from app.utils.datetime import from_db_utc, to_utc


class UTCDateTime(TypeDecorator[datetime]):
    """Persist UTC instants in timezone-naive database datetime columns.

    MySQL DATETIME does not retain timezone information. Values are normalized
    to UTC before binding, and database-naive values are made UTC-aware on
    retrieval. ``fsp`` may be set to 6 for future DATETIME(6) columns; existing
    schema precision is unchanged unless a migration changes it.
    """

    impl = DateTime
    cache_ok = True

    def __init__(self, *, fsp: int | None = None) -> None:
        if fsp is not None and not 0 <= fsp <= 6:
            raise ValueError("fsp must be between 0 and 6.")
        self.fsp = fsp
        super().__init__(timezone=False)

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "mysql":
            return dialect.type_descriptor(mysql.DATETIME(fsp=self.fsp))
        return dialect.type_descriptor(DateTime(timezone=False))

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        return to_utc(value).replace(tzinfo=None)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        return from_db_utc(value)
