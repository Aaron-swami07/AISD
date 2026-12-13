from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.models.game_slot import CollegeTimeSlot
from app.models.game import Game
from app.services.game_scheduling import actual_playing_interval, intervals_overlap, slots_to_reserve
from app.services.slot_service import SlotService


@pytest.mark.parametrize(
    ("extension", "reserved_ids"),
    [(0, ["base"]), (15, ["base", "next"]), (30, ["base", "next"]), (45, ["base", "next"])],
)
def test_extension_interval_and_reserved_slot_set(extension: int, reserved_ids: list[str]) -> None:
    base = CollegeTimeSlot(
        id="base", slot_code="20261214-1400", campus_date=date(2026, 12, 14),
        start_time=time(14), end_time=time(15),
    )
    next_slot = CollegeTimeSlot(
        id="next", slot_code="20261214-1500", campus_date=date(2026, 12, 14),
        start_time=time(15), end_time=time(16),
    )
    after_pair = CollegeTimeSlot(
        id="after", slot_code="20261214-1600", campus_date=date(2026, 12, 14),
        start_time=time(16), end_time=time(17),
    )
    reserved = slots_to_reserve([base, next_slot, after_pair], extension)
    start, end = actual_playing_interval(base, extension)

    assert start == datetime(2026, 12, 14, 8, 30, tzinfo=timezone.utc)
    assert end == start + timedelta(hours=1, minutes=extension)
    assert len(reserved) == (1 if extension == 0 else 2)
    assert [slot.id for slot in reserved] == reserved_ids
    assert after_pair not in reserved
    assert not intervals_overlap(start, end, end, end + timedelta(hours=1))


@pytest.mark.parametrize("extension", [-1, 10, 60])
def test_invalid_extensions_are_rejected(extension: int) -> None:
    slot = CollegeTimeSlot(
        id="base", slot_code="20261214-1400", campus_date=date(2026, 12, 14),
        start_time=time(14), end_time=time(15),
    )
    with pytest.raises(ValueError, match="Unsupported extension"):
        slots_to_reserve([slot], extension)


@pytest.mark.parametrize(
    "following",
    [
        None,
        CollegeTimeSlot(
            id="gap", slot_code="20261214-1530", campus_date=date(2026, 12, 14),
            start_time=time(15, 30), end_time=time(16, 30),
        ),
    ],
)
def test_extension_requires_an_immediately_contiguous_following_slot(following) -> None:
    base = CollegeTimeSlot(
        id="base", slot_code="20261214-1400", campus_date=date(2026, 12, 14),
        start_time=time(14), end_time=time(15),
    )
    candidates = [base] if following is None else [base, following]
    with pytest.raises(ValueError, match="immediately following"):
        slots_to_reserve(candidates, 15)


def test_overlap_uses_half_open_actual_playing_intervals() -> None:
    first_start = datetime(2026, 12, 14, 8, 30, tzinfo=timezone.utc)
    first_end = first_start + timedelta(hours=1, minutes=15)
    assert intervals_overlap(
        first_start, first_end,
        first_start + timedelta(minutes=30), first_end + timedelta(hours=1),
    )
    assert not intervals_overlap(
        first_start, first_end,
        first_end, first_end + timedelta(hours=1),
    )


def test_individual_slot_and_reservation_locks_follow_chronological_order() -> None:
    day = date(2026, 12, 14)
    slots = {
        "later": SimpleNamespace(id="later", campus_date=day, start_time=time(15)),
        "first": SimpleNamespace(id="first", campus_date=day, start_time=time(14)),
        "tie-b": SimpleNamespace(id="tie-b", campus_date=day, start_time=time(14)),
    }

    class FakeRows(list):
        def all(self):
            return list(self)

    class FakeSession:
        def __init__(self):
            self.slot_lock_ids = []
            self.reservation_lock_ids = []

        def execute(self, _statement):
            # Deliberately return metadata in an order different from lock order.
            assert _statement._for_update_arg is None
            return FakeRows([
                SimpleNamespace(id="later", campus_date=day, start_time=time(15)),
                SimpleNamespace(id="tie-b", campus_date=day, start_time=time(14)),
                SimpleNamespace(id="first", campus_date=day, start_time=time(14)),
            ])

        def scalar(self, statement):
            assert statement._for_update_arg is not None
            entity = statement.column_descriptions[0]["entity"]
            clauses = getattr(statement.whereclause, "clauses", (statement.whereclause,))
            key = "id" if entity is CollegeTimeSlot else "active_slot_id"
            requested_id = next(clause.right.value for clause in clauses if clause.left.key == key)
            if entity is CollegeTimeSlot:
                self.slot_lock_ids.append(requested_id)
                return slots[requested_id]
            self.reservation_lock_ids.append(requested_id)
            return SimpleNamespace(slot_id=requested_id, game_id="game")

    db = FakeSession()
    service = SlotService(db)
    locked = service._lock_slots_chronologically(["later", "tie-b", "first"])
    reservations = service._lock_active_reservations_for_slots(locked)

    assert db.slot_lock_ids == ["first", "tie-b", "later"]
    assert db.reservation_lock_ids == ["first", "tie-b", "later"]
    assert [slot.id for slot in locked] == ["first", "tie-b", "later"]
    assert [reservation.slot_id for reservation in reservations] == ["first", "tie-b", "later"]


def test_affected_games_are_locked_individually_in_primary_key_order() -> None:
    games = {game_id: SimpleNamespace(id=game_id) for game_id in ("c", "a", "b")}

    class FakeSession:
        def __init__(self):
            self.lock_ids = []

        def scalar(self, statement):
            assert statement._for_update_arg is not None
            assert statement.column_descriptions[0]["entity"] is Game
            assert statement.whereclause.left.key == "id"
            game_id = statement.whereclause.right.value
            self.lock_ids.append(game_id)
            return games[game_id]

    db = FakeSession()
    locked = SlotService(db)._lock_games_by_id(["c", "a", "b", "a"])

    assert db.lock_ids == ["a", "b", "c"]
    assert [game.id for game in locked] == ["a", "b", "c"]


def test_date_window_generation_uses_separate_transaction_without_touching_caller(monkeypatch) -> None:
    events = []
    class FakeScalars(list):
        def all(self):
            return list(self)

    generation_session = SimpleNamespace(
        execute=lambda _statement: FakeScalars([
            SimpleNamespace(id="slot-1", campus_date=date(2026, 12, 14), start_time=time(14)),
        ]),
        commit=lambda: events.append("commit"),
        rollback=lambda: events.append("rollback"),
        close=lambda: events.append("close"),
    )

    class CallerSession:
        def get_bind(self):
            return "caller-engine"

        def commit(self):
            events.append("caller-commit")

        def rollback(self):
            events.append("caller-rollback")

    def factory(**kwargs):
        assert kwargs["bind"] == "caller-engine"
        return lambda: generation_session

    def generate(_self):
        events.append("generate")

    monkeypatch.setattr("app.services.slot_service.sessionmaker", factory)
    monkeypatch.setattr(SlotService, "ensure_window", generate)

    target_metadata = SlotService(CallerSession())._ensure_date_window_in_separate_transaction(date(2026, 12, 14))

    assert events == ["generate", "commit", "close"]
    assert target_metadata == {"slot-1": (date(2026, 12, 14), time(14), "slot-1")}


def test_listing_keeps_one_complete_window_when_campus_midnight_passes(monkeypatch) -> None:
    before_midnight = datetime(2026, 12, 12, 18, 29, 59, tzinfo=timezone.utc)
    after_midnight = datetime(2026, 12, 12, 18, 30, 1, tzinfo=timezone.utc)
    clock = {"now": before_midnight, "calls": 0}

    def fake_utc_now():
        clock["calls"] += 1
        return clock["now"]

    class FakeScalars(list):
        def all(self):
            return list(self)

    class FakeSession:
        def __init__(self):
            self.statements = []
            self.generated_rows = []

        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="other"))

        def scalars(self, statement):
            self.statements.append(statement)
            return FakeScalars()

        def execute(self, statement, parameters=None):
            self.generated_rows = parameters
            # Simulate the wall clock crossing midnight during the generation phase.
            clock["now"] = after_midnight

    monkeypatch.setattr("app.services.slot_service.utc_now", fake_utc_now)
    db = FakeSession()
    slots = SlotService(db).list_window()

    assert clock["calls"] == 1
    assert len(db.generated_rows) == 20
    assert {row["campus_date"] for row in db.generated_rows} == {
        date(2026, 12, 12) + timedelta(days=offset) for offset in range(5)
    }
    assert slots == []
    listing_params = db.statements[-1].compile().params
    assert listing_params["campus_date_1"] == date(2026, 12, 12)
    assert listing_params["campus_date_2"] == date(2026, 12, 16)
