import uuid
from datetime import datetime
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.types import UTCDateTime


class OwnershipOffer(Base):
    __tablename__="ownership_offers"
    __table_args__=(UniqueConstraint("active_game_id",name="uq_ownership_active_game"),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    game_id: Mapped[str]=mapped_column(ForeignKey("games.id",ondelete="RESTRICT"),index=True)
    active_game_id: Mapped[str | None]=mapped_column(ForeignKey("games.id",ondelete="RESTRICT"),nullable=True)
    previous_owner_id: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    initiated_by: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    claimed_by: Mapped[str | None]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"),nullable=True)
    opened_at: Mapped[datetime]=mapped_column(UTCDateTime(fsp=6))
    expires_at: Mapped[datetime]=mapped_column(UTCDateTime(fsp=6))
    resolved_at: Mapped[datetime | None]=mapped_column(UTCDateTime(fsp=6),nullable=True)
    status: Mapped[str]=mapped_column(String(16))
    reason: Mapped[str]=mapped_column(String(1000))


class OwnershipNotice(Base):
    __tablename__="ownership_notices"
    __table_args__=(UniqueConstraint("offer_id","user_id","kind",name="uq_ownership_notice"),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    offer_id: Mapped[str]=mapped_column(ForeignKey("ownership_offers.id",ondelete="RESTRICT"))
    user_id: Mapped[str]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    kind: Mapped[str]=mapped_column(String(24))
    created_at: Mapped[datetime]=mapped_column(UTCDateTime(fsp=6))
