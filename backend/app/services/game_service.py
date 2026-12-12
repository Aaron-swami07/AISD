import base64
import binascii
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfoNotFoundError

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.models.game import Game, GameLifecycleEvent, GameParticipant
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.user import User
from app.repositories.game_repository import GameRepository
from app.repositories.sport_repository import SportRepository
from app.repositories.user_repository import UserRepository
from app.schemas.game import GameCreateRequest, GameListResponse, GameResponse, game_response
from app.utils.datetime import to_local_timezone, to_utc, utc_now

ACTIVE_OWNED_GAME_LIMIT = 2
DEFAULT_GAME_PAGE_SIZE = 50
MAX_GAME_PAGE_SIZE = 100


class GameNotFoundError(Exception):
    """Game or active format is unavailable."""


class GameOwnershipLimitError(Exception):
    """The student already owns the maximum number of active games."""


class GameCreatorNotAuthorizedError(Exception):
    """The authenticated account is no longer eligible to create a game."""


class InvalidGameRequestError(Exception):
    """A validly shaped request violates game business rules."""


class InvalidGameCursorError(Exception):
    """The opaque pagination cursor is malformed or unsupported."""


class GameCancellationForbiddenError(Exception):
    """The actor is not currently authorized for this cancellation operation."""


class GameCancellationConflictError(Exception):
    """The game cannot be cancelled in its current state or at this time."""


class InvalidGameCancellationReasonError(Exception):
    """A cancellation reason violates the endpoint's reason policy."""


class GameLockUnavailableError(Exception):
    """A transient MySQL deadlock or lock timeout aborted the operation."""


def _normalize_cancellation_reason(
    reason: str | None, *, required: bool
) -> str | None:
    if reason is None:
        if required:
            raise InvalidGameCancellationReasonError
        return None
    trimmed = reason.strip()
    if not trimmed or len(trimmed) > 1000:
        raise InvalidGameCancellationReasonError
    return trimmed


def _is_mysql_lock_error(exc: OperationalError) -> bool:
    original_args = getattr(exc.orig, "args", ())
    if not original_args:
        return False
    try:
        return int(original_args[0]) in {1205, 1213}
    except (TypeError, ValueError):
        return False


def _encode_cursor(game: Game) -> str:
    payload = json.dumps(
        {
            "scheduled_start_at": to_utc(game.scheduled_start_at).isoformat(),
            "id": game.id,
        },
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str | None) -> tuple[datetime | None, str | None]:
    if cursor is None:
        return None, None
    if not cursor or len(cursor) > 1024:
        raise InvalidGameCursorError("Invalid game cursor.")
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        payload = json.loads(raw)
        if not isinstance(payload, dict) or set(payload) != {"scheduled_start_at", "id"}:
            raise ValueError
        if not isinstance(payload["scheduled_start_at"], str) or not isinstance(payload["id"], str):
            raise ValueError
        scheduled_start = datetime.fromisoformat(payload["scheduled_start_at"])
        if scheduled_start.tzinfo is None or scheduled_start.utcoffset() is None:
            raise ValueError
        game_id = str(UUID(payload["id"]))
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, binascii.Error) as exc:
        raise InvalidGameCursorError("Invalid game cursor.") from exc
    return scheduled_start.astimezone(timezone.utc), game_id


class GameService:
    """Application rules and transaction boundaries for game APIs."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.games = GameRepository(db)
        self.sports = SportRepository(db)
        self.users = UserRepository(db)

    def create(self, authenticated_user: User, request: GameCreateRequest) -> GameResponse:
        """Create the game, creator seat and audit event in the current transaction."""
        try:
            # Authentication has already queried in this request-scoped Session, so
            # SQLAlchemy has autobegun a transaction. Do not nest db.begin() here.
            creator = self.users.get_by_id(
                authenticated_user.id,
                for_update=True,
                populate_existing=True,
            )
            if (
                creator is None
                or creator.role is not UserRole.STUDENT
                or not creator.is_active
                or not creator.is_email_verified
            ):
                raise GameCreatorNotAuthorizedError

            active_games = self.games.lock_active_owned_games(creator.id)
            if len(active_games) >= ACTIVE_OWNED_GAME_LIMIT:
                raise GameOwnershipLimitError

            format_and_sport = self.sports.get_active_format_with_sport(
                str(request.game_format_id)
            )
            if format_and_sport is None:
                raise GameNotFoundError
            game_format, sport = format_and_sport

            target_count = request.target_player_count
            if not game_format.min_players <= target_count <= game_format.max_players:
                raise InvalidGameRequestError(
                    "target_player_count must be within the selected format's player range."
                )

            now = utc_now()
            scheduled_start = to_utc(request.scheduled_start_at)
            if scheduled_start <= now + timedelta(hours=4):
                raise InvalidGameRequestError(
                    "scheduled_start_at must be strictly more than four hours from now."
                )
            try:
                campus_now = to_local_timezone(now, settings.CAMPUS_TIMEZONE)
                campus_start = to_local_timezone(scheduled_start, settings.CAMPUS_TIMEZONE)
            except (ValueError, ZoneInfoNotFoundError) as exc:
                raise RuntimeError("CAMPUS_TIMEZONE is invalid.") from exc
            if not campus_now.date() <= campus_start.date() <= campus_now.date() + timedelta(days=4):
                raise InvalidGameRequestError(
                    "scheduled_start_at must fall between today and the next four campus dates."
                )

            game = Game(
                creator_id=creator.id,
                game_format_id=game_format.id,
                scheduled_start_at=scheduled_start,
                venue_description=sport.venue_description,
                target_player_count=target_count,
                minimum_player_count=game_format.min_players,
                status=GameStatus.CONFIRMED,
                created_at=now,
                updated_at=now,
            )
            participant = GameParticipant(
                game=game,
                user_id=creator.id,
                status=ParticipantStatus.CONFIRMED,
                created_at=now,
                updated_at=now,
            )
            lifecycle_event = GameLifecycleEvent(
                game=game,
                actor_user_id=creator.id,
                event_type="GAME_CREATED",
                from_status=None,
                to_status=GameStatus.CONFIRMED,
                occurred_at=now,
            )
            self.db.add_all((game, participant, lifecycle_event))
            self.db.flush()
            response = game_response(
                game=game,
                sport=sport,
                game_format=game_format,
                confirmed_player_count=1,
                reader_user_id=creator.id,
            )
            self.db.commit()
            return response
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc):
                raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback()
            raise

    def list_games(
        self,
        *,
        reader: User,
        limit: int = DEFAULT_GAME_PAGE_SIZE,
        cursor: str | None = None,
        sport_id: UUID | None = None,
        status_filter: GameStatus | None = None,
    ) -> GameListResponse:
        cursor_start, cursor_id = _decode_cursor(cursor)
        rows = self.games.list_page(
            limit=limit + 1,
            cursor_start=cursor_start,
            cursor_id=cursor_id,
            sport_id=str(sport_id) if sport_id else None,
            status_filter=status_filter,
        )
        has_more = len(rows) > limit
        visible_rows = rows[:limit]
        items = [
            game_response(
                game=game,
                sport=sport,
                game_format=game_format,
                confirmed_player_count=count,
                reader_user_id=reader.id,
            )
            for game, game_format, sport, count in visible_rows
        ]
        next_cursor = _encode_cursor(visible_rows[-1][0]) if has_more and visible_rows else None
        return GameListResponse(items=items, next_cursor=next_cursor)

    def get_game(self, *, game_id: UUID, reader: User) -> GameResponse:
        row = self.games.get_by_id(str(game_id))
        if row is None:
            raise GameNotFoundError
        game, game_format, sport, confirmed_count = row
        return game_response(
            game=game,
            sport=sport,
            game_format=game_format,
            confirmed_player_count=confirmed_count,
            reader_user_id=reader.id,
        )

    def _lock_cancellation_rows(
        self,
        *,
        game_id: str,
        authenticated_actor: User,
        required_role: UserRole,
        creator_only: bool,
    ) -> tuple[User, Game]:
        # This first read discovers the owner lock key only. State and ownership
        # authorization are checked again after the locking reads below.
        preliminary_creator_id = self.games.get_creator_id(game_id)
        if preliminary_creator_id is None:
            raise GameNotFoundError

        # All user rows are locked in ascending ID order before any game row.
        # This preserves the creation path's owner-user-before-game lock order.
        locked_users = self.users.lock_many_by_id(
            (preliminary_creator_id, authenticated_actor.id)
        )
        creator = locked_users.get(preliminary_creator_id)
        actor = locked_users.get(authenticated_actor.id)
        if creator is None:
            raise GameNotFoundError
        if (
            actor is None
            or actor.role is not required_role
            or not actor.is_active
            or not actor.is_email_verified
        ):
            raise GameCancellationForbiddenError
        if creator_only and actor.id != creator.id:
            raise GameCancellationForbiddenError

        game = self.games.get_by_id_for_update(game_id)
        if game is None:
            raise GameNotFoundError
        if game.creator_id != preliminary_creator_id:
            # Ownership transfer is not supported. Never acquire a newly
            # discovered owner row after the game lock has been taken.
            raise GameCancellationConflictError
        if creator_only and actor.id != game.creator_id:
            raise GameCancellationForbiddenError
        if game.status is not GameStatus.CONFIRMED:
            raise GameCancellationConflictError
        return actor, game

    def _build_cancellation_response(self, game: Game, reader: User) -> GameResponse:
        row = self.games.get_by_id(game.id)
        if row is None:
            raise GameNotFoundError
        current_game, game_format, sport, confirmed_count = row
        return game_response(
            game=current_game,
            sport=sport,
            game_format=game_format,
            confirmed_player_count=confirmed_count,
            reader_user_id=reader.id,
        )

    def cancel_by_creator(
        self,
        *,
        game_id: UUID,
        authenticated_actor: User,
        reason: str | None,
    ) -> GameResponse:
        normalized_reason = _normalize_cancellation_reason(reason, required=False)
        try:
            actor, game = self._lock_cancellation_rows(
                game_id=str(game_id),
                authenticated_actor=authenticated_actor,
                required_role=UserRole.STUDENT,
                creator_only=True,
            )
            now = utc_now()
            scheduled_start = to_utc(game.scheduled_start_at)
            if now >= scheduled_start:
                raise GameCancellationConflictError

            points_delta = (
                1
                if scheduled_start - now > timedelta(hours=4)
                else 2
            )
            game.status = GameStatus.CANCELLED
            game.updated_at = now
            self.db.flush()

            cancellation_event = GameLifecycleEvent(
                game_id=game.id,
                actor_user_id=actor.id,
                event_type="GAME_CANCELLED_BY_CREATOR",
                from_status=GameStatus.CONFIRMED,
                to_status=GameStatus.CANCELLED,
                occurred_at=now,
                reason=normalized_reason,
            )
            self.db.add(cancellation_event)
            self.db.flush()

            # source_event_id is unique; flush the event first so its generated
            # primary key is available for the ledger FK.
            self.db.add(
                GamePenaltyLedgerEntry(
                    user_id=game.creator_id,
                    game_id=game.id,
                    source_event_id=cancellation_event.id,
                    points_delta=points_delta,
                    created_at=now,
                )
            )
            self.db.flush()
            response = self._build_cancellation_response(game, actor)
            self.db.commit()
            return response
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc):
                raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback()
            raise

    def cancel_by_coordinator(
        self,
        *,
        game_id: UUID,
        authenticated_actor: User,
        reason: str,
    ) -> GameResponse:
        normalized_reason = _normalize_cancellation_reason(reason, required=True)
        assert normalized_reason is not None
        try:
            actor, game = self._lock_cancellation_rows(
                game_id=str(game_id),
                authenticated_actor=authenticated_actor,
                required_role=UserRole.SPORTS_COORDINATOR,
                creator_only=False,
            )
            now = utc_now()
            game.status = GameStatus.CANCELLED
            game.updated_at = now
            self.db.flush()

            cancellation_event = GameLifecycleEvent(
                game_id=game.id,
                actor_user_id=actor.id,
                event_type="GAME_CANCELLED_BY_COORDINATOR",
                from_status=GameStatus.CONFIRMED,
                to_status=GameStatus.CANCELLED,
                occurred_at=now,
                reason=normalized_reason,
            )
            self.db.add(cancellation_event)
            self.db.flush()

            # Coordinator cancellations deliberately have no penalty-ledger row.
            response = self._build_cancellation_response(game, actor)
            self.db.commit()
            return response
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc):
                raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback()
            raise
