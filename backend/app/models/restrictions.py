import uuid
from datetime import datetime
from sqlalchemy import ForeignKey, String, Integer, Boolean, CheckConstraint, event
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.types import UTCDateTime


class RestrictionState(Base):
    __tablename__="restriction_states"
    __table_args__=(CheckConstraint("points >= 0",name="ck_restriction_points_nonnegative"),)
    user_id: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"),primary_key=True)
    points: Mapped[int]=mapped_column(Integer,default=0)
    restricted_until: Mapped[datetime | None]=mapped_column(UTCDateTime(fsp=6),nullable=True)
    cycle_started_at: Mapped[datetime]=mapped_column(UTCDateTime(fsp=6))
    reviewed: Mapped[bool]=mapped_column(Boolean,default=False)


class PenaltyWaiver(Base):
    __tablename__="penalty_waivers"
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    penalty_id: Mapped[str]=mapped_column(ForeignKey("game_penalty_ledger.id",ondelete="RESTRICT"),unique=True)
    requested_by: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    reason: Mapped[str]=mapped_column(String(1000))
    status: Mapped[str]=mapped_column(String(16),default="PENDING")
    requested_at: Mapped[datetime]=mapped_column(UTCDateTime(fsp=6))
    reviewed_by: Mapped[str | None]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"),nullable=True)
    reviewed_at: Mapped[datetime | None]=mapped_column(UTCDateTime(fsp=6),nullable=True)
    decision_reason: Mapped[str | None]=mapped_column(String(1000),nullable=True)


class RestrictionEvent(Base):
    __tablename__="restriction_events"
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    user_id: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"),index=True)
    kind: Mapped[str]=mapped_column(String(32))
    occurred_at: Mapped[datetime]=mapped_column(UTCDateTime(fsp=6))
    detail: Mapped[str]=mapped_column(String(1000))


@event.listens_for(RestrictionEvent,"before_update")
@event.listens_for(RestrictionEvent,"before_delete")
def preserve_restriction_event(*args):
    raise ValueError("Restriction events are immutable.")
