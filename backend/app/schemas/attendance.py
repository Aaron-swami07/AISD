from typing import Literal
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WitnessOpportunity(BaseModel):
    model_config = ConfigDict(extra='forbid')
    report_id: str
    game_id: str
    target_name: str
    reported_at: datetime
    can_submit: Literal[True] = True


class WitnessEligibility(WitnessOpportunity):
    server_time: datetime


class WitnessCursor(BaseModel):
    before_at: datetime
    before_id: str


class WitnessOpportunities(BaseModel):
    items: list[WitnessOpportunity]
    next_cursor: WitnessCursor | None
    server_time: datetime


class AttendanceCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class EvidenceCommand(AttendanceCommand):
    statement: str = Field(min_length=1, max_length=2000)
    evidence: str = Field(default="", max_length=4000)

    @field_validator("statement", "evidence", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


class NoShowReportCommand(EvidenceCommand):
    participant_id: UUID


class NoShowDecisionCommand(AttendanceCommand):
    outcome: Literal["CONFIRMED", "OVERTURNED"]
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value
