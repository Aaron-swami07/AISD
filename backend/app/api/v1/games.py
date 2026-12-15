from typing import Annotated
from uuid import UUID
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.exc import OperationalError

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
    SlotListResponse,
    SlotResponse,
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
    LegacyScheduleUnavailableError,
    GameScheduleConflictError,
    GameSlotUnavailableError,
    ParticipationConflictError,
    RestrictionServiceUnavailableError,
)
from app.services.slot_service import SlotCancellationError, SlotReservationRaceError, SlotService, SlotUnavailableError
from app.services.university_policy import UniversityPolicyUnavailable

router = APIRouter(prefix="/games", tags=["games"])
game_reader = require_roles(
    UserRole.STUDENT,
    UserRole.SPORTS_COORDINATOR,
    UserRole.ADMINISTRATOR,
)
slot_reader = require_roles(UserRole.STUDENT, UserRole.SPORTS_COORDINATOR)
RESTRICTION_GATE_UNAVAILABLE_DETAIL = (
    "Game creation and joining are disabled until authoritative penalty restriction checks are available."
)


def get_game_service(db: Session = Depends(get_db)) -> GameService:
    return GameService(db)


def _new_slot_cancellation_session(service: GameService) -> Session:
    """Create the operation-owned transaction on the request's configured engine."""
    factory = sessionmaker(bind=service.db.get_bind(), autoflush=False, autocommit=False)
    return factory()


@router.post(
    "",
    response_model=GameResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a game",
    responses={
        422: {"description": "The request or schedule is invalid."},
        503: {"description": "Creation is paused or required policy/restriction checks are unavailable."},
    },
)
def create_game(
    payload: GameCreateRequest,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_student),
) -> GameResponse:
    try:
        return service.create(current_user, payload)
    except UniversityPolicyUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except RestrictionServiceUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=RESTRICTION_GATE_UNAVAILABLE_DETAIL,
            headers={"Retry-After": "86400"},
        ) from exc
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
    except GameScheduleConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The selected slot conflicts with another confirmed game.") from exc
    except ParticipationConflictError as exc:
        raise HTTPException(409,str(exc)) from exc
    except GameSlotUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The selected slot or required extension slot is no longer available.") from exc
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
    except LegacyScheduleUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Fixed-slot booking is unavailable while active legacy games lack slot mappings.",
            headers={"Retry-After": "60"},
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


@router.get("/slots", response_model=SlotListResponse, summary="List generated campus slots")
def list_slots(
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(slot_reader),
) -> SlotListResponse:
    del current_user
    try:
        slots = service.slots.list_window()
        result = SlotListResponse(items=[SlotResponse(
            id=slot.id, slot_code=slot.slot_code, campus_date=slot.campus_date,
            start_time=slot.start_time, end_time=slot.end_time, status=slot.status.value,
        ) for slot in slots])
        service.db.commit()
        return result
    except OperationalError as exc:
        service.db.rollback()
        raise HTTPException(
            status_code=503,
            detail="The slot window could not be refreshed due to temporary database contention. Please retry.",
            headers={"Retry-After": "1"},
        ) from exc
    except Exception:
        service.db.rollback()
        raise


@router.delete("/slots/{slot_id}", response_model=SlotListResponse, summary="Cancel one campus slot")
def cancel_slot(
    slot_id: UUID,
    payload: CoordinatorCancellationRequest,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_coordinator),
) -> SlotListResponse:
    operation_db = _new_slot_cancellation_session(service)
    try:
        slots = SlotService(operation_db).cancel(actor=current_user, reason=payload.reason, slot_id=str(slot_id))
        response = SlotListResponse(items=[SlotResponse(
            id=slot.id, slot_code=slot.slot_code, campus_date=slot.campus_date,
            start_time=slot.start_time, end_time=slot.end_time, status=slot.status.value,
        ) for slot in slots])
        operation_db.commit()
        return response
    except SlotUnavailableError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=404, detail="Slot not found or already cancelled.") from exc
    except SlotCancellationError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=409, detail="The slot or its game cannot be cancelled in its current state.") from exc
    except SlotReservationRaceError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=503, detail="Slot state changed concurrently; please retry.", headers={"Retry-After": "1"}) from exc
    except OperationalError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=503, detail="Slot cancellation failed due to temporary contention.", headers={"Retry-After": "1"}) from exc
    except Exception:
        operation_db.rollback()
        raise
    finally:
        operation_db.close()


@router.delete("/slots/date/{campus_date}", response_model=SlotListResponse, summary="Cancel all slots for one campus date")
def cancel_slots_for_date(
    campus_date: date,
    payload: CoordinatorCancellationRequest,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_coordinator),
) -> SlotListResponse:
    operation_db = _new_slot_cancellation_session(service)
    try:
        slots = SlotService(operation_db).cancel(actor=current_user, reason=payload.reason, campus_date=campus_date)
        response = SlotListResponse(items=[SlotResponse(
            id=slot.id, slot_code=slot.slot_code, campus_date=slot.campus_date,
            start_time=slot.start_time, end_time=slot.end_time, status=slot.status.value,
        ) for slot in slots])
        operation_db.commit()
        return response
    except SlotUnavailableError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=404, detail="No slots exist for the selected date.") from exc
    except SlotCancellationError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=409, detail="A reserved game cannot be cancelled in its current state.") from exc
    except SlotReservationRaceError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=503, detail="Slot state changed concurrently; please retry.", headers={"Retry-After": "1"}) from exc
    except OperationalError as exc:
        operation_db.rollback()
        raise HTTPException(status_code=503, detail="Slot cancellation failed due to temporary contention.", headers={"Retry-After": "1"}) from exc
    except Exception:
        operation_db.rollback()
        raise
    finally:
        operation_db.close()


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


@router.post("/{game_id}/participants", response_model=GameResponse)
def join_game(
    game_id: UUID,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_student),
) -> GameResponse:
    try:
        return service.join_game(game_id=game_id, authenticated_actor=current_user)
    except RestrictionServiceUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=RESTRICTION_GATE_UNAVAILABLE_DETAIL,
            headers={"Retry-After": "86400"},
        ) from exc
    except GameNotFoundError as exc: raise HTTPException(404,"Game unavailable.") from exc
    except GameCreatorNotAuthorizedError as exc: raise HTTPException(403,"Active verified student required.") from exc
    except (ParticipationConflictError,GameScheduleConflictError) as exc: raise HTTPException(409,str(exc) or "Participation conflict.") from exc
    except LegacyScheduleUnavailableError as exc: raise HTTPException(503,"Legacy schedule requires review.") from exc
    except GameLockUnavailableError as exc: raise HTTPException(503,"Temporary contention.",headers={"Retry-After":"1"}) from exc


@router.delete("/{game_id}/participants/me", response_model=GameResponse)
def leave_game(
    game_id: UUID,
    service: GameService = Depends(get_game_service),
    current_user: User = Depends(require_student),
) -> GameResponse:
    try:
        return service.leave_game(game_id=game_id, authenticated_actor=current_user)
    except GameNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Game not found.") from exc
    except GameCreatorNotAuthorizedError as exc:
        raise HTTPException(status_code=403, detail="Only active, verified students may leave games.") from exc
    except ParticipationConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc) or "The game or participant cannot be left in its current state.") from exc
    except GameLockUnavailableError as exc:
        raise HTTPException(status_code=503, detail="Leave could not be completed due to temporary contention.", headers={"Retry-After": "1"}) from exc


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
