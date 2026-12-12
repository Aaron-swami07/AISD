import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SportCategory
from app.utils.datetime import utc_now


class Sport(Base):
    """Developer-configured sport catalog entry."""

    __tablename__ = "sports"
    __table_args__ = (
        UniqueConstraint("name", name="uq_sports_name"),
        Index("ix_sports_active_name", "is_active", "name"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[SportCategory] = mapped_column(
        SAEnum(
            SportCategory,
            name="sport_category_enum",
            native_enum=False,
            length=16,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    venue_description: Mapped[str] = mapped_column(String(500), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    game_formats: Mapped[list["GameFormat"]] = relationship(
        back_populates="sport",
        order_by="(GameFormat.name, GameFormat.id)",
        passive_deletes="all",
    )


class GameFormat(Base):
    """Player-count rules for a developer-configured sport format."""

    __tablename__ = "game_formats"
    __table_args__ = (
        UniqueConstraint("sport_id", "name", name="uq_game_formats_sport_name"),
        CheckConstraint("min_players > 0", name="ck_game_formats_min_players_positive"),
        CheckConstraint(
            "max_players >= min_players", name="ck_game_formats_max_players_gte_min"
        ),
        Index("ix_game_formats_sport_active_name", "sport_id", "is_active", "name"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    sport_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sports.id", name="fk_game_formats_sport_id_sports", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    min_players: Mapped[int] = mapped_column(Integer, nullable=False)
    max_players: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    sport: Mapped[Sport] = relationship(back_populates="game_formats")
