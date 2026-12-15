from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_coordinator, require_student
from app.db.session import get_db
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.models.user import User
from app.schemas.game import RecoveryInvestigationResponse, UndoLeaveRequest, UndoLeaveResponse
from app.services.game_service import GameLockUnavailableError, RestrictionServiceUnavailableError
from app.services.leave_recovery import LeaveRecoveryService, RecoveryNotFoundError, RecoveryRequestConflictError

router = APIRouter(prefix="/games", tags=["leave recovery"])


@router.post("/{game_id}/participants/me/undo-leave", response_model=UndoLeaveResponse)
def undo_leave(game_id: UUID, payload: UndoLeaveRequest,
               db: Session = Depends(get_db), actor: User = Depends(require_student)):
    try:
        result = LeaveRecoveryService(db).recover(
            game_id=game_id, actor_id=actor.id,
            leave_event_id=payload.leave_event_id, request_id=payload.request_id,
        )
    except RestrictionServiceUnavailableError as exc:
        raise HTTPException(503, "Undo Leave is unavailable until authoritative restriction checks are integrated.",
                            headers={"Retry-After": "86400"}) from exc
    except RecoveryNotFoundError as exc:
        raise HTTPException(404, "Leave event not found for this student and game.") from exc
    except RecoveryRequestConflictError as exc:
        raise HTTPException(409, "This request identifier belongs to another recovery request.") from exc
    except GameLockUnavailableError as exc:
        raise HTTPException(503, "Temporary contention. Retry using the same request identifier.",
                            headers={"Retry-After": "1"}) from exc
    if result["outcome"] != "RESTORED":
        from fastapi.encoders import jsonable_encoder
        raise HTTPException(409, detail=jsonable_encoder(result))
    return result


@router.get("/{game_id}/leave-recovery-attempts", response_model=list[RecoveryInvestigationResponse])
def investigation(game_id: UUID, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                  db: Session = Depends(get_db), actor: User = Depends(require_coordinator)):
    """Read-only investigation. No forced restoration or arbitrary penalty edits."""
    rows = db.scalars(select(LeaveRecoveryAttempt).where(
        LeaveRecoveryAttempt.game_id == str(game_id),
    ).order_by(LeaveRecoveryAttempt.occurred_at.desc(), LeaveRecoveryAttempt.id.desc()).offset(offset).limit(limit))
    return [{**LeaveRecoveryService._result(row), "actor_user_id": row.actor_user_id,
             "participant_id": row.participant_id} for row in rows]
