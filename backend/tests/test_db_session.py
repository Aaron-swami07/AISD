import pytest

import app.db.session as db_session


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

