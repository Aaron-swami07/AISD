"""Private student projections; no roster, venue, token or other-user identities."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import GameStatus
from app.schemas.game import GameFormatResponse, GameSportResponse


class StudentGame(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    sport: GameSportResponse
    game_format: GameFormatResponse
    scheduled_start_at: datetime
    actual_end_at: datetime | None
    status: GameStatus
    confirmed_player_count: int = Field(ge=0)
    target_player_count: int = Field(gt=0)
    is_owner: bool


class StudentSchedule(BaseModel):
    items: list[StudentGame]
    total: int = Field(ge=0)
    next_cursor: str | None
    server_time: datetime
    timezone: Literal['Asia/Kolkata'] = 'Asia/Kolkata'


class StudentSeatOffer(BaseModel):
    id: str
    expires_at: datetime


class StudentWaitlistEntry(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    game: StudentGame
    joined_at: datetime
    offer_state: Literal['NONE', 'OPEN', 'EXPIRED', 'UNAVAILABLE']
    offer: StudentSeatOffer | None


class StudentWaitlist(BaseModel):
    items: list[StudentWaitlistEntry]
    total: int = Field(ge=0)
    next_cursor: str | None
    server_time: datetime
    timezone: Literal['Asia/Kolkata'] = 'Asia/Kolkata'
