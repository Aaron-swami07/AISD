from datetime import datetime
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.enums import GameStatus, ParticipantStatus
from app.models.game import Game, GameParticipant
from app.models.sport import GameFormat, Sport


class GameRepository:
    """Persistence queries for game creation and read APIs."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def lock_active_owned_games(self, creator_id: str) -> list[str]:
        """Use a locking/current read for quota enforcement on MySQL InnoDB."""
        statement = (
            select(Game.id)
            .where(
                func.coalesce(Game.current_owner_id, Game.creator_id) == creator_id,
                Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
            )
            .order_by(Game.id)
            .limit(2)
            .with_for_update()
        )
        return list(self.db.scalars(statement).all())

    def get_creator_id(self, game_id: str) -> str | None:
        """Read the owner lock key; callers must revalidate under the game lock."""
        return self.db.scalar(select(func.coalesce(Game.current_owner_id, Game.creator_id)).where(Game.id == game_id))

    def get_by_id_for_update(self, game_id: str) -> Game | None:
        """Return the current game row while acquiring its InnoDB update lock."""
        statement = (
            select(Game)
            .where(Game.id == game_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(statement)

    def confirmed_participant_games_for_update(self, user_id: str) -> list[Game]:
        """Current locking read used while the participant's user row is already locked."""
        participant_games = select(GameParticipant.game_id).where(
            GameParticipant.user_id == user_id,
            GameParticipant.status == ParticipantStatus.CONFIRMED,
        )
        statement = (
            select(Game)
            .where(
                Game.id.in_(participant_games),
                Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
            )
            .order_by(Game.id)
            .with_for_update(of=Game)
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(statement).all())

    def lock_confirmed_participation_rows(self, user_id: str, game_ids: list[str]) -> set[str]:
        """Lock participant rows only after the transaction has locked slots/reservations."""
        if not game_ids:
            return set()
        rows = self.db.scalars(
            select(GameParticipant)
            .where(
                GameParticipant.game_id.in_(game_ids),
                GameParticipant.user_id == user_id,
                GameParticipant.status == ParticipantStatus.CONFIRMED,
            )
            .order_by(GameParticipant.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()
        return {row.game_id for row in rows}

    def list_page(
        self,
        *,
        limit: int,
        cursor_start: datetime | None,
        cursor_id: str | None,
        sport_id: str | None,
        status_filter: GameStatus | None,
    ) -> list[tuple[Game, GameFormat, Sport, int]]:
        confirmed_count = (
            select(func.count(GameParticipant.id))
            .where(
                GameParticipant.game_id == Game.id,
                GameParticipant.status == ParticipantStatus.CONFIRMED,
            )
            .correlate(Game)
            .scalar_subquery()
        )
        statement = (
            select(Game, GameFormat, Sport, confirmed_count.label("confirmed_count"))
            .join(GameFormat, Game.game_format_id == GameFormat.id)
            .join(Sport, GameFormat.sport_id == Sport.id)
        )
        if status_filter is None:
            statement = statement.where(
                Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS))
            )
        else:
            statement = statement.where(Game.status == status_filter)
        if sport_id is not None:
            statement = statement.where(Sport.id == sport_id)
        if cursor_start is not None and cursor_id is not None:
            statement = statement.where(
                or_(
                    Game.scheduled_start_at > cursor_start,
                    and_(
                        Game.scheduled_start_at == cursor_start,
                        Game.id > cursor_id,
                    ),
                )
            )
        statement = statement.order_by(Game.scheduled_start_at, Game.id).limit(limit)
        return [
            (game, game_format, sport, int(count))
            for game, game_format, sport, count in self.db.execute(statement).all()
        ]

    def get_by_id(
        self, game_id: str
    ) -> tuple[Game, GameFormat, Sport, int] | None:
        confirmed_count = (
            select(func.count(GameParticipant.id))
            .where(
                GameParticipant.game_id == Game.id,
                GameParticipant.status == ParticipantStatus.CONFIRMED,
            )
            .correlate(Game)
            .scalar_subquery()
        )
        statement = (
            select(Game, GameFormat, Sport, confirmed_count.label("confirmed_count"))
            .join(GameFormat, Game.game_format_id == GameFormat.id)
            .join(Sport, GameFormat.sport_id == Sport.id)
            .where(Game.id == game_id)
        )
        row = self.db.execute(statement).one_or_none()
        if row is None:
            return None
        game, game_format, sport, count = row
        return game, game_format, sport, int(count)
