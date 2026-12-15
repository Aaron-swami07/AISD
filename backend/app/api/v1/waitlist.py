from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.waitlist import WaitlistEntry, WaitlistOffer
from app.api.deps import require_student
from app.db.session import get_db
from app.models.user import User
from app.services.waitlist import WaitlistService, WaitlistConflict
from app.services.game_service import RestrictionServiceUnavailableError, GameLockUnavailableError

router=APIRouter(prefix="/games",tags=["waitlist"])


class ClaimRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    offer_id: UUID


def execute(db,game_id,actor,action,offer_id=None):
    try:
        return WaitlistService(db).operate(game_id=game_id,actor_id=actor.id,action=action,offer_id=offer_id)
    except RestrictionServiceUnavailableError as exc:
        raise HTTPException(503,"Waitlist joining and claims require Milestone 5 restriction integration.") from exc
    except WaitlistConflict as exc:
        raise HTTPException(409,str(exc)) from exc
    except GameLockUnavailableError as exc:
        raise HTTPException(503,"Temporary contention; refresh before retrying.",headers={"Retry-After":"1"}) from exc


@router.post("/{game_id}/waitlist")
def join(game_id:UUID,db:Session=Depends(get_db),actor:User=Depends(require_student)):
    return execute(db,game_id,actor,"join")


@router.get("/{game_id}/waitlist/me")
def state(game_id:UUID,db:Session=Depends(get_db),actor:User=Depends(require_student)):
    entry=db.scalar(select(WaitlistEntry).where(WaitlistEntry.game_id==str(game_id),WaitlistEntry.user_id==actor.id))
    if entry is None: return {"status":"NONE","offer":None}
    offer=db.get(WaitlistOffer,entry.offer_id) if entry.offer_id else None
    now=WaitlistService(db).now()
    active=entry.status=="WAITING" and offer is not None and offer.status=="OPEN" and now<offer.expires_at
    return {"status":entry.status,"offer":{"id":offer.id,"expires_at":offer.expires_at} if active else None}


@router.delete("/{game_id}/waitlist/me")
def remove(game_id:UUID,db:Session=Depends(get_db),actor:User=Depends(require_student)):
    return execute(db,game_id,actor,"remove")


@router.post("/{game_id}/waitlist/claim")
def claim(game_id:UUID,payload:ClaimRequest,db:Session=Depends(get_db),actor:User=Depends(require_student)):
    return execute(db,game_id,actor,"claim",payload.offer_id)
