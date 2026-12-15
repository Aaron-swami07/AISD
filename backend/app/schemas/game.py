from datetime import date, datetime, time, timezone
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import GameStatus, SportCategory


def _trim_cancellation_reason(value: object, *, required: bool) -> object:
    if value is None and not required:
        return None
    if not isinstance(value, str):
        return value
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("reason must not be blank.")
    if len(trimmed) > 1000:
        raise ValueError("reason must be at most 1000 characters after trimming.")
    return trimmed


class CreatorCancellationRequest(BaseModel):
    """Optional creator-provided reason; actor and penalty are server-derived."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = None

    @field_validator("reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> object:
        return _trim_cancellation_reason(value, required=False)


class CoordinatorCancellationRequest(BaseModel):
    """Required operational reason for a Coordinator cancellation."""

    model_config = ConfigDict(extra="forbid")

    reason: str

    @field_validator("reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> object:
        return _trim_cancellation_reason(value, required=True)


class GameCreateRequest(BaseModel):
    """Student selects a generated base slot; identity and venue are server-derived."""

    model_config = ConfigDict(extra="forbid")

    game_format_id: UUID
    starting_slot_id: UUID
    extension_minutes: Annotated[int, Field(strict=True, ge=0, le=45)] = 0
    target_player_count: Annotated[int, Field(strict=True, gt=0)]

    @field_validator("extension_minutes")
    @classmethod
    def validate_extension(cls, value: int) -> int:
        if value not in {0, 15, 30, 45}:
            raise ValueError("extension_minutes must be one of 0, 15, 30, or 45.")
        return value


class SlotResponse(BaseModel):
    id: str
    slot_code: str
    campus_date: date
    start_time: time
    end_time: time
    status: str


class SlotListResponse(BaseModel):
    items: list[SlotResponse]


class GameSportResponse(BaseModel):
    id: str
    name: str
    category: SportCategory


class GameFormatResponse(BaseModel):
    id: str
    name: str


class GameResponse(BaseModel):
    """Public-safe game representation without participant or actor identities."""

    model_config = ConfigDict(extra="forbid")

    id: str
    sport: GameSportResponse
    game_format: GameFormatResponse
    venue_description: str | None
    scheduled_start_at: datetime
    starting_slot_id: str | None
    actual_end_at: datetime | None
    extension_minutes: int | None
    booked_slot_count: int | None
    target_player_count: int
    minimum_player_count: int
    status: GameStatus
    confirmed_player_count: int = Field(ge=0)
    created_at: datetime
    is_creator: bool
    is_owner: bool = False
    leave_event_id: str | None = None
    undo_leave_deadline: datetime | None = None


class UndoLeaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    leave_event_id: UUID
    request_id: UUID


class UndoLeaveResponse(BaseModel):
    attempt_id: str
    request_id: str
    game_id: str
    leave_event_id: str
    outcome: str
    occurred_at: datetime


class RecoveryInvestigationResponse(UndoLeaveResponse):
    actor_user_id: str
    participant_id: str


class GameListResponse(BaseModel):
    items: list[GameResponse]
    next_cursor: str | None


def game_response(
    *,
    game,
    sport,
    game_format,
    confirmed_player_count: int,
    reader_user_id: str,
) -> GameResponse:
    """Build a safe response explicitly so ORM-only fields cannot leak."""
    return GameResponse(
        id=game.id,
        sport=GameSportResponse(
            id=sport.id,
            name=sport.name,
            category=sport.category,
        ),
        game_format=GameFormatResponse(
            id=game_format.id,
            name=game_format.name,
        ),
        venue_description=game.venue_description,
        scheduled_start_at=game.scheduled_start_at.astimezone(timezone.utc),
        starting_slot_id=game.starting_slot_id,
        actual_end_at=(game.actual_end_at.astimezone(timezone.utc) if game.actual_end_at is not None else None),
        extension_minutes=game.extension_minutes,
        booked_slot_count=game.booked_slot_count,
        target_player_count=game.target_player_count,
        minimum_player_count=game.minimum_player_count,
        status=game.status,
        confirmed_player_count=confirmed_player_count,
        created_at=game.created_at.astimezone(timezone.utc),
        is_creator=game.creator_id == reader_user_id,
        is_owner=(game.current_owner_id or game.creator_id) == reader_user_id,
    )
