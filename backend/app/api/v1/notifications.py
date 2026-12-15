from uuid import UUID
from datetime import datetime
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,ConfigDict
from sqlalchemy import select,and_,or_
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.notifications import Notification
from app.services.lifecycle import database_now

router=APIRouter(prefix="/notifications",tags=["notifications"])


class ReadRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    read:bool=True


def public(row):
    return dict(id=row.id,game_id=row.game_id,kind=row.kind,title=row.title,body=row.body,
                created_at=row.created_at,read_at=row.read_at)


@router.get("")
def inbox(limit:int=Query(50,ge=1,le=100),before_at:datetime|None=None,before_id:UUID|None=None,
          db:Session=Depends(get_db),actor:User=Depends(get_current_user)):
    if (before_at is None)!=(before_id is None):raise HTTPException(422,"Both cursor fields are required.")
    if before_at is not None and before_at.utcoffset() is None:raise HTTPException(422,"Cursor requires a timezone.")
    query=select(Notification).where(Notification.user_id==actor.id)
    if before_at is not None:
        query=query.where(or_(Notification.created_at<before_at,and_(Notification.created_at==before_at,Notification.id<str(before_id))))
    rows=list(db.scalars(query.order_by(Notification.created_at.desc(),Notification.id.desc()).limit(limit+1)))
    items=rows[:limit]
    return {"items":[public(row) for row in items],"next_cursor":dict(before_at=items[-1].created_at,before_id=items[-1].id) if len(rows)>limit else None}


@router.patch("/{notification_id}/read")
def mark_read(notification_id:UUID,payload:ReadRequest,db:Session=Depends(get_db),actor:User=Depends(get_current_user)):
    try:
        row=db.scalar(select(Notification).where(Notification.id==str(notification_id),Notification.user_id==actor.id).with_for_update())
        if row is None:raise HTTPException(404,"Notification unavailable.")
        if payload.read and row.read_at is None:row.read_at=database_now(db)
        elif not payload.read:row.read_at=None
        result=public(row);db.commit();return result
    except Exception:db.rollback();raise
