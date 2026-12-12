import pytest
from sqlalchemy import create_engine, event

import app.db.session as db_session
from app.db.timezone import configure_mysql_utc_session, set_mysql_session_utc


class _SpySession:
    def __init__(self) -> None:
        self.rolled_back = False
        self.closed = False

    def rollback(self) -> None:
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True


def test_get_db_yields_session_and_closes_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    spy = _SpySession()
    monkeypatch.setattr(db_session, "SessionLocal", lambda: spy)

    generator = db_session.get_db()
    yielded = next(generator)
    assert yielded is spy

    with pytest.raises(StopIteration):
        next(generator)

    assert spy.rolled_back is False
    assert spy.closed is True


def test_get_db_rolls_back_and_closes_on_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    spy = _SpySession()
    monkeypatch.setattr(db_session, "SessionLocal", lambda: spy)

    generator = db_session.get_db()
    yielded = next(generator)
    assert yielded is spy

    with pytest.raises(RuntimeError, match="boom"):
        generator.throw(RuntimeError("boom"))

    assert spy.rolled_back is True
    assert spy.closed is True


def test_session_local_binds_to_single_engine() -> None:
    assert db_session.SessionLocal.kw["bind"] is db_session.engine


def test_mysql_utc_session_hook_is_registered_without_connecting() -> None:
    assert event.contains(db_session.engine, "connect", set_mysql_session_utc)


def test_mysql_utc_session_hook_sets_session_timezone() -> None:
    class Cursor:
        def __init__(self) -> None:
            self.statement: str | None = None
            self.closed = False

        def execute(self, statement: str) -> None:
            self.statement = statement

        def close(self) -> None:
            self.closed = True

    class Connection:
        def __init__(self) -> None:
            self.cursor_instance = Cursor()

        def cursor(self) -> Cursor:
            return self.cursor_instance

    connection = Connection()
    set_mysql_session_utc(connection, object())

    assert connection.cursor_instance.statement == "SET SESSION time_zone = '+00:00'"
    assert connection.cursor_instance.closed is True


def test_utc_session_configuration_is_a_noop_for_sqlite() -> None:
    sqlite_engine = create_engine("sqlite:///:memory:")
    try:
        configure_mysql_utc_session(sqlite_engine)
        assert not event.contains(sqlite_engine, "connect", set_mysql_session_utc)
    finally:
        sqlite_engine.dispose()

