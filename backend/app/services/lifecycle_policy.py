"""Pure worker decisions: no database access, clock sampling or side effects.

The worker supplies a DB-authoritative UTC clock and immutable event snapshots
under game locks. Callers persist decisions and notification intent atomically.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

TERMINAL = frozenset({"COMPLETED", "CANCELLED", "CLOSED", "ENDED_EARLY"})


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Lifecycle decisions require aware UTC instants.")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class ParticipationFact:
    sequence: int
    kind: str
    at: datetime


def readiness_count(histories: dict[str, tuple[ParticipationFact, ...]], deadline: datetime) -> int | None:
    """Count participation at the checkpoint, never today's count after downtime.

The adapter must include every durable participant, including LEFT rows. Missing,
incomplete or inconsistent history requires review rather than guessed readiness.
"""
    deadline = utc(deadline)
    if not histories:
        return None
    count = 0
    for facts in histories.values():
        if not facts:
            return None
        current = False
        at_deadline = False
        previous_time = None
        for expected, fact in enumerate(sorted(facts, key=lambda item: item.sequence), 1):
            instant = utc(fact.at)
            if fact.sequence != expected or (previous_time is not None and instant < previous_time):
                return None
            if expected == 1:
                if fact.kind != "JOINED":
                    return None
                current = True
            elif fact.kind == "LEFT" and current:
                current = False
            elif fact.kind == "UNDO_LEFT" and not current:
                current = True
            else:
                return None
            if instant <= deadline:
                at_deadline = current
            previous_time = instant
        count += int(at_deadline)
    return count


@dataclass(frozen=True)
class Transition:
    status: str
    effective_at: datetime
    event: str


@dataclass(frozen=True)
class LifecyclePlan:
    transitions: tuple[Transition, ...] = ()
    record_readiness: bool = False
    review_reason: str | None = None


def plan_lifecycle(*, status: str, start: datetime, end: datetime | None,
                   minimum: int, now: datetime, players_at_deadline: int | None,
                   readiness_recorded: bool = False) -> LifecyclePlan:
    """Readiness, start and completion catch up in chronological order.

An already IN_PROGRESS legacy game is not silently certified ready or completed
without a trustworthy end time. Terminal states never reopen.
"""
    now, start = utc(now), utc(start)
    if status in TERMINAL:
        return LifecyclePlan()
    if status not in {"CONFIRMED", "IN_PROGRESS"} or minimum <= 0:
        raise ValueError("Invalid lifecycle input.")
    if end is None:
        return LifecyclePlan(review_reason="Legacy game has no trustworthy actual end.")
    end = utc(end)
    if end <= start:
        raise ValueError("Actual end must follow start.")
    deadline = start - timedelta(hours=4)
    if status == "IN_PROGRESS":
        if now < start:
            return LifecyclePlan(review_reason="IN_PROGRESS precedes scheduled start.")
        return LifecyclePlan((Transition("COMPLETED", end, "GAME_COMPLETED"),)) if now >= end else LifecyclePlan()
    if now < deadline:
        return LifecyclePlan()
    if not readiness_recorded:
        if players_at_deadline is None:
            return LifecyclePlan(review_reason="Checkpoint participation history requires review.")
        if players_at_deadline < minimum:
            return LifecyclePlan((Transition("CANCELLED", deadline, "GAME_CANCELLED_UNDER_MINIMUM"),))
    transitions = []
    if now >= start:
        transitions.append(Transition("IN_PROGRESS", start, "GAME_STARTED"))
    if now >= end:
        transitions.append(Transition("COMPLETED", end, "GAME_COMPLETED"))
    return LifecyclePlan(tuple(transitions), record_readiness=not readiness_recorded)
