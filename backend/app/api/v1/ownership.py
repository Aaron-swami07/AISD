from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.game import Game, GameParticipant
from app.models.ownership import OwnershipOffer
from app.models.enums import ParticipantStatus
from app.services.ownership import owner_id
from app.api.deps import require_student, require_roles
from app.db.session import get_db
from app.models.user import User
from app.models.enums import UserRole
from app.services.ownership import OwnershipService, OwnershipConflict
from app.services.game_service import RestrictionServiceUnavailableError, GameLockUnavailableError

router=APIRouter(prefix="/games",tags=["ownership"])
initiator=require_roles(UserRole.STUDENT,UserRole.SPORTS_COORDINATOR)


class OpenRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    reason:str=Field(min_length=1,max_length=1000)


class ClaimRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    offer_id:UUID


def execute(db,game_id,actor,action,**kwargs):
    try:
        return OwnershipService(db).operate(game_id=game_id,actor_id=actor.id,action=action,**kwargs)
    except OwnershipConflict as exc: raise HTTPException(409,str(exc)) from exc
    except RestrictionServiceUnavailableError as exc:
        raise HTTPException(503,"Ownership claims require Milestone 5 restriction integration.") from exc
    except GameLockUnavailableError as exc:
        raise HTTPException(503,"Temporary contention; refresh before retrying.",headers={"Retry-After":"1"}) from exc


@router.post("/{game_id}/ownership/relinquish")
def relinquish(game_id:UUID,payload:OpenRequest,db:Session=Depends(get_db),actor:User=Depends(initiator)):
    return execute(db,game_id,actor,"open",reason=payload.reason)


@router.post("/{game_id}/ownership/claim")
def claim(game_id:UUID,payload:ClaimRequest,db:Session=Depends(get_db),actor:User=Depends(require_student)):
    return execute(db,game_id,actor,"claim",offer_id=payload.offer_id)


@router.get("/{game_id}/ownership")
def state(game_id:UUID,db:Session=Depends(get_db),actor:User=Depends(initiator)):
    game=db.get(Game,str(game_id))
    if game is None: raise HTTPException(404,"Game unavailable.")
    member=db.scalar(select(GameParticipant.id).where(GameParticipant.game_id==game.id,
        GameParticipant.user_id==actor.id,GameParticipant.status==ParticipantStatus.CONFIRMED))
    if not member and actor.role is not UserRole.SPORTS_COORDINATOR:
        raise HTTPException(403,"Confirmed participation required.")
    offer=db.scalar(select(OwnershipOffer).where(OwnershipOffer.active_game_id==game.id))
    return {"is_owner":owner_id(game)==actor.id,"offer":{
        "id":offer.id,"expires_at":offer.expires_at,"status":offer.status,
        "expired":OwnershipService(db).now()>=offer.expires_at,
    } if offer else None}
