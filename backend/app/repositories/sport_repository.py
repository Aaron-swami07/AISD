from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.sport import GameFormat, Sport


class SportRepository:
    """Read operations for the developer-configured sports catalog."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active_with_formats(self) -> list[Sport]:
        statement = (
            select(Sport)
            .where(Sport.is_active.is_(True))
            .options(
                selectinload(
                    Sport.game_formats.and_(GameFormat.is_active.is_(True))
                )
            )
            .order_by(Sport.name, Sport.id)
        )
        return list(self.db.scalars(statement).all())

    def get_active(self, sport_id: str) -> Sport | None:
        statement = select(Sport).where(
            Sport.id == sport_id,
            Sport.is_active.is_(True),
        )
        return self.db.scalar(statement)

    def list_active_formats(self, sport_id: str) -> list[GameFormat]:
        statement = (
            select(GameFormat)
            .where(
                GameFormat.sport_id == sport_id,
                GameFormat.is_active.is_(True),
            )
            .order_by(GameFormat.name, GameFormat.id)
        )
        return list(self.db.scalars(statement).all())

    def get_active_format_with_sport(
        self, game_format_id: str
    ) -> tuple[GameFormat, Sport] | None:
        """Return one active format only when its associated sport is active."""
        statement = (
            select(GameFormat)
            .join(GameFormat.sport)
            .where(
                GameFormat.id == game_format_id,
                GameFormat.is_active.is_(True),
                Sport.is_active.is_(True),
            )
            .options(joinedload(GameFormat.sport))
        )
        game_format = self.db.scalar(statement)
        if game_format is None:
            return None
        return game_format, game_format.sport
