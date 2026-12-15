from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_coordinator
from app.db.session import get_db
from app.models.user import User
from app.schemas.attendance import AttendanceCommand, EvidenceCommand, NoShowReportCommand, NoShowDecisionCommand
from app.schemas.attendance import WitnessEligibility, WitnessOpportunities
from app.services.attendance import AttendanceService, AttendanceUnavailable, AttendanceForbidden, AttendanceNotFound, AttendanceConflict, AttendanceInvalidCursor
from app.services.game_service import GameLockUnavailableError

router = APIRouter(tags=["attendance and no-show cases"])


def get_attendance_service(db: Session = Depends(get_db)):
    return AttendanceService(db)


def invoke(operation):
    try:
        return operation()
    except AttendanceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except AttendanceForbidden as exc:
        raise HTTPException(403, str(exc)) from exc
    except AttendanceNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except AttendanceInvalidCursor as exc:
        raise HTTPException(422, str(exc)) from exc
    except AttendanceConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except GameLockUnavailableError as exc:
        raise HTTPException(503, "Temporary contention; retry explicitly with the same request ID.", headers={"Retry-After": "1"}) from exc


def witness_read(operation, response):
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Vary'] = 'Authorization'
    try:
        return invoke(operation)
    except SQLAlchemyError as exc:
        raise HTTPException(503, 'Witness opportunities could not be loaded. Please refresh.') from exc


@router.get('/games/{game_id}/witness-opportunities', response_model=WitnessOpportunities)
def witness_opportunities(game_id: UUID, response: Response, limit: int = Query(20, ge=1, le=50),
                          before_at: datetime | None = None, before_id: UUID | None = None,
                          service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return witness_read(lambda: service.witness_opportunities(game_id=game_id, actor_id=actor.id,
        limit=limit, before_at=before_at, before_id=before_id), response)


@router.get('/no-show-reports/{report_id}/witness-eligibility', response_model=WitnessEligibility)
def witness_eligibility(report_id: UUID, response: Response, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return witness_read(lambda: service.witness_eligibility(report_id=report_id, actor_id=actor.id), response)


@router.post("/games/{game_id}/attendance/check-in")
def checkin(game_id: UUID, payload: AttendanceCommand, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.execute(action="checkin", game_id=game_id, actor_id=actor.id, command=payload))


@router.get("/games/{game_id}/attendance/me")
def personal(game_id: UUID, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.attendance(game_id=game_id, actor_id=actor.id))


@router.get("/games/{game_id}/attendance")
def roster(game_id: UUID, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.attendance(game_id=game_id, actor_id=actor.id, roster=True))


@router.post("/games/{game_id}/no-show-reports")
def report(game_id: UUID, payload: NoShowReportCommand, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.execute(action="report", game_id=game_id, actor_id=actor.id, command=payload))


@router.get("/no-show-reports/me")
def my_reports(limit: int = Query(50, ge=1, le=100), before_at: datetime | None = None, before_id: UUID | None = None,
               service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.cases(actor_id=actor.id, limit=limit, before_at=before_at, before_id=before_id))


@router.get("/no-show-reports/{report_id}")
def case(report_id: UUID, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.case(report_id=report_id, actor_id=actor.id))


@router.post("/no-show-reports/{report_id}/statements")
def statement(report_id: UUID, payload: EvidenceCommand, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.execute(action="statement", report_id=report_id, actor_id=actor.id, command=payload))


@router.post("/no-show-reports/{report_id}/response")
def response(report_id: UUID, payload: EvidenceCommand, service=Depends(get_attendance_service), actor: User = Depends(get_current_user)):
    return invoke(lambda: service.execute(action="response", report_id=report_id, actor_id=actor.id, command=payload))


@router.get("/coordinator/no-show-reports")
def queue(limit: int = Query(50, ge=1, le=100), before_at: datetime | None = None, before_id: UUID | None = None,
          stage: Literal["READY_FOR_REVIEW", "AWAITING_RESPONSE", "RESOLVED", "ALL"] = "READY_FOR_REVIEW",
          service=Depends(get_attendance_service), actor: User = Depends(require_coordinator)):
    return invoke(lambda: service.cases(actor_id=actor.id, coordinator=True, limit=limit, before_at=before_at, before_id=before_id, queue=stage))


@router.post("/coordinator/no-show-reports/{report_id}/decision")
def decision(report_id: UUID, payload: NoShowDecisionCommand, service=Depends(get_attendance_service), actor: User = Depends(require_coordinator)):
    return invoke(lambda: service.execute(action="decision", report_id=report_id, actor_id=actor.id, command=payload))
