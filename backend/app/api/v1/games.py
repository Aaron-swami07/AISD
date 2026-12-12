from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_coordinator, require_roles, require_student
from app.db.session import get_db
from app.models.enums import GameStatus, UserRole
from app.models.user import User
from app.schemas.game import (
    CoordinatorCancellationRequest,
    CreatorCancellationRequest,
    GameCreateRequest,
    GameListResponse,
    GameResponse,
)
from app.services.game_service import (
    GameCreatorNotAuthorizedError,
    GameCancellationConflictError,
    GameCancellationForbiddenError,
    GameLockUnavailableError,
    GameNotFoundError,
    GameOwnershipLimitError,
    GameService,
    InvalidGameCancellationReasonError,
    InvalidGameCursorError,
    InvalidGameRequestError,
)

router = APIRouter(prefix="/games", tags=["games"])
game_reader = require_roles(
    UserRole.STUDENT,
    UserRole.SPORTS_COORDINATOR,
    UserRole.ADMINISTRATOR,
)


def get_game_service(db: Session = Depends(get_db)) -> GameService:
    return GameService(db)


@router.post(
    "",
    response_model=GameResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a game",
    responses={
        403: {"description": "Only active, verified students may create games."},
        404: {"description": "The selected format or sport is unavailable."},
        409: {"description": "The active owned-game limit has been reached."},
        422: {"description": "The request or schedule is invalid."},
        503: {"description": "Temporary database lock contention."},
    },
)
def create_game(
    payload: GameCreateRequest,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_student),
) -> GameResponse:
    try:
        return service.create(current_user, payload)
    except GameCreatorNotAuthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only active, verified students may create games.",
        ) from exc
    except GameNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The selected game format or sport is unavailable.",
        ) from exc
    except GameOwnershipLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The maximum of two active owned games has been reached.",
        ) from exc
    except InvalidGameRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except GameLockUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Game creation could not be completed due to temporary contention. Please retry.",
            headers={"Retry-After": "1"},
        ) from exc


@router.get(
    "",
    response_model=GameListResponse,
    summary="List games",
)
def list_games(
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(game_reader),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=1024)] = None,
    sport_id: UUID | None = None,
    status_filter: Annotated[GameStatus | None, Query(alias="status")] = None,
) -> GameListResponse:
    try:
        return service.list_games(
            reader=current_user,
            limit=limit,
            cursor=cursor,
            sport_id=sport_id,
            status_filter=status_filter,
        )
    except InvalidGameCursorError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid game cursor.",
        ) from exc


@router.get(
    "/{game_id}",
    response_model=GameResponse,
    summary="Get game details",
    responses={404: {"description": "Game not found."}},
)
def get_game(
    game_id: UUID,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(game_reader),
) -> GameResponse:
    try:
        return service.get_game(game_id=game_id, reader=current_user)
    except GameNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Game not found.",
        ) from exc


def _raise_cancellation_http_error(exc: Exception) -> None:
    if isinstance(exc, GameNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Game not found.",
        ) from exc
    if isinstance(exc, (GameCancellationForbiddenError, GameCreatorNotAuthorizedError)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to cancel this game.",
        ) from exc
    if isinstance(exc, GameCancellationConflictError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The game cannot be cancelled in its current state or at this time.",
        ) from exc
    if isinstance(exc, InvalidGameCancellationReasonError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The cancellation reason is invalid.",
        ) from exc
    if isinstance(exc, GameLockUnavailableError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cancellation could not be completed due to temporary contention. Please retry.",
            headers={"Retry-After": "1"},
        ) from exc
    raise exc


@router.post(
    "/{game_id}/cancel",
    response_model=GameResponse,
    summary="Cancel your confirmed game",
    responses={
        403: {"description": "Only the active, verified creator may cancel this game."},
        404: {"description": "Game not found."},
        409: {"description": "Game state or scheduled start prevents cancellation."},
        422: {"description": "The optional reason is invalid."},
        503: {"description": "Temporary database lock contention."},
    },
)
def cancel_game_by_creator(
    game_id: UUID,
    payload: CreatorCancellationRequest | None = None,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_student),
) -> GameResponse:
    try:
        return service.cancel_by_creator(
            game_id=game_id,
            authenticated_actor=current_user,
            reason=payload.reason if payload is not None else None,
        )
    except (
        GameNotFoundError,
        GameCancellationForbiddenError,
        GameCancellationConflictError,
        InvalidGameCancellationReasonError,
        GameLockUnavailableError,
    ) as exc:
        _raise_cancellation_http_error(exc)


@router.post(
    "/{game_id}/coordinator-cancel",
    response_model=GameResponse,
    summary="Cancel a confirmed game for an operational reason",
    responses={
        403: {"description": "Only an active, verified Sports Coordinator may use this operation."},
        404: {"description": "Game not found."},
        409: {"description": "Game is not in CONFIRMED state."},
        422: {"description": "A nonblank reason is required."},
        503: {"description": "Temporary database lock contention."},
    },
)
def cancel_game_by_coordinator(
    game_id: UUID,
    payload: CoordinatorCancellationRequest,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_coordinator),
) -> GameResponse:
    try:
        return service.cancel_by_coordinator(
            game_id=game_id,
            authenticated_actor=current_user,
            reason=payload.reason,
        )
    except (
        GameNotFoundError,
        GameCancellationForbiddenError,
        GameCancellationConflictError,
        InvalidGameCancellationReasonError,
        GameLockUnavailableError,
    ) as exc:
        _raise_cancellation_http_error(exc)
