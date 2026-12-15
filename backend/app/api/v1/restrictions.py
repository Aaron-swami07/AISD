from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import require_student, require_coordinator
from app.db.session import get_db
from app.models.user import User
from app.models.restrictions import PenaltyWaiver
from app.repositories.user_repository import UserRepository
from app.services.restrictions import RestrictionService, RestrictionUnavailable, WaiverConflict

router=APIRouter(tags=["restrictions"])


class WaiverRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    penalty_id:UUID
    reason:str=Field(min_length=1,max_length=1000)


class ReviewRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    decision:Literal["APPROVE","REJECT"]
    reason:str=Field(min_length=1,max_length=1000)


@router.get("/restrictions/me")
def state(db:Session=Depends(get_db),actor:User=Depends(require_student)):
    try:
        UserRepository(db).get_by_id(actor.id,for_update=True,populate_existing=True)
        service=RestrictionService(db);now=service.now();row=service.state_locked(actor.id,now)
        from app.services.notifications import stage_restriction_events
        stage_restriction_events(db,actor.id,now)
        result={"points":row.points,"restricted_until":row.restricted_until,"server_time":now}
        db.commit();return result
    except RestrictionUnavailable as exc:
        db.rollback();raise HTTPException(503,str(exc)) from exc
    except Exception: db.rollback();raise


@router.post("/penalty-waivers")
def request(payload:WaiverRequest,db:Session=Depends(get_db),actor:User=Depends(require_student)):
    try: return RestrictionService(db).request_waiver(actor_id=actor.id,penalty_id=payload.penalty_id,reason=payload.reason)
    except WaiverConflict as exc: raise HTTPException(409,str(exc)) from exc


@router.get("/penalty-waivers")
def list_pending(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),db:Session=Depends(get_db),actor:User=Depends(require_coordinator)):
    return [RestrictionService.public(row) for row in db.scalars(select(PenaltyWaiver).where(PenaltyWaiver.status=="PENDING").order_by(PenaltyWaiver.requested_at,PenaltyWaiver.id).offset(offset).limit(limit))]


@router.get("/penalty-waivers/me")
def my_waivers(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),db:Session=Depends(get_db),actor:User=Depends(require_student)):
    return [RestrictionService.public(row) for row in db.scalars(select(PenaltyWaiver).where(PenaltyWaiver.requested_by==actor.id).order_by(PenaltyWaiver.requested_at.desc(),PenaltyWaiver.id).offset(offset).limit(limit))]


@router.post("/penalty-waivers/{waiver_id}/review")
def review(waiver_id:UUID,payload:ReviewRequest,db:Session=Depends(get_db),actor:User=Depends(require_coordinator)):
    try: return RestrictionService(db).review_waiver(actor_id=actor.id,waiver_id=waiver_id,approve=payload.decision=="APPROVE",reason=payload.reason)
    except WaiverConflict as exc: raise HTTPException(409,str(exc)) from exc
    except RestrictionUnavailable as exc: raise HTTPException(503,str(exc)) from exc
