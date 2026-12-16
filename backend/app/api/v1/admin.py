"""Administrator reads over existing records; no mutation or activation controls."""
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.enums import GameStatus, UserRole
from app.models.game import Game
from app.models.user import User
from app.schemas.administration import UserAccessCommand, SettingsCommand
from app.services.administration import (AdministrationService, AdminUnavailable, AdminForbidden,
    AdminNotFound, AdminConflict, AdminInvalidCursor)

router = APIRouter(prefix='/admin', tags=['administration'], dependencies=[Depends(require_admin)])


def get_administration_service(db: Session = Depends(get_db)):
    # Authentication may already have opened a transaction. Commands own a fresh
    # session so they never commit authentication or other request-scoped work.
    with Session(bind=db.get_bind(), autoflush=False) as operation_db:
        yield AdministrationService(operation_db)


def invoke_admin(operation):
    try:
        return operation()
    except AdminUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except AdminForbidden as exc:
        raise HTTPException(403, str(exc)) from exc
    except AdminNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except AdminConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except AdminInvalidCursor as exc:
        raise HTTPException(422, str(exc)) from exc


@router.patch('/users/{user_id}/access')
def change_user_access(user_id: UUID, payload: UserAccessCommand,
                       actor: User = Depends(require_admin), service=Depends(get_administration_service)):
    return invoke_admin(lambda: service.execute(actor_id=actor.id, target_id=user_id, command=payload))


@router.get('/settings')
def read_settings(response: Response, actor: User = Depends(require_admin), service=Depends(get_administration_service)):
    response.headers['Cache-Control'] = 'no-store'
    return invoke_admin(lambda: service.settings(actor.id))


@router.put('/settings')
def change_settings(payload: SettingsCommand, actor: User = Depends(require_admin), service=Depends(get_administration_service)):
    return invoke_admin(lambda: service.execute(actor_id=actor.id, command=payload))


@router.get('/audit')
def read_audit(response: Response, limit: int = Query(25, ge=1, le=100), before_at: datetime | None = None,
               before_id: UUID | None = None, target_user_id: UUID | None = None,
               actor: User = Depends(require_admin), service=Depends(get_administration_service)):
    response.headers['Cache-Control'] = 'no-store'
    return invoke_admin(lambda: service.audit(actor.id, limit=limit, before_at=before_at,
                                              before_id=before_id, target_user_id=target_user_id))


class DirectoryUser(BaseModel):
    id: str
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    is_email_verified: bool


class DirectoryPage(BaseModel):
    items: list[DirectoryUser]
    next_after_id: str | None


class Analytics(BaseModel):
    start_date: date
    end_date: date
    timezone: str = 'Asia/Kolkata'
    total_scheduled_games: int
    games_by_current_status: dict[str, int]
    non_cancelled_games: int
    definition: str = 'Scheduled start in the inclusive campus date range; current lifecycle status. Non-cancelled excludes CANCELLED only. These counts are not attendance or participation rates.'


@router.get('/users', response_model=DirectoryPage)
def directory(response: Response, db: Session = Depends(get_db),
              limit: int = Query(25, ge=1, le=100), after_id: UUID | None = None,
              q: str = Query('', max_length=150), role: UserRole | None = None,
              active: bool | None = None):
    response.headers['Cache-Control'] = 'no-store'
    # Explicit projections prevent credential/token fields from entering results.
    query = select(User.id, User.full_name, User.email, User.role,
                   User.is_active, User.is_email_verified)
    if after_id is not None:
        query = query.where(User.id > str(after_id))
    if role is not None:
        query = query.where(User.role == role)
    if active is not None:
        query = query.where(User.is_active == active)
    if q.strip():
        query = query.where(or_(User.full_name.contains(q.strip(), autoescape=True),
                                User.email.contains(q.strip(), autoescape=True)))
    with db.no_autoflush:
        rows = db.execute(query.order_by(User.id).limit(limit + 1)).mappings().all()
    return {'items': [dict(row) for row in rows[:limit]],
            'next_after_id': rows[limit - 1]['id'] if len(rows) > limit else None}


def campus_bounds(start_date: date, end_date: date):
    if end_date < start_date or (end_date - start_date).days > 365 or end_date == date.max:
        raise HTTPException(422, 'Choose an ordered date range of at most 366 days.')
    zone = ZoneInfo('Asia/Kolkata')
    return (datetime.combine(start_date, time.min, zone).astimezone(timezone.utc),
            datetime.combine(end_date + timedelta(days=1), time.min, zone).astimezone(timezone.utc))


@router.get('/analytics', response_model=Analytics)
def analytics(start_date: date, end_date: date, response: Response,
              db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    start, end = campus_bounds(start_date, end_date)
    with db.no_autoflush:
        rows = db.execute(select(Game.status, func.count(Game.id)).where(
            Game.scheduled_start_at >= start, Game.scheduled_start_at < end
        ).group_by(Game.status)).all()
    counts = {status.value: 0 for status in GameStatus}
    counts.update({status.value: count for status, count in rows})
    total = sum(counts.values())
    return dict(start_date=start_date, end_date=end_date, total_scheduled_games=total,
                games_by_current_status=counts,
                non_cancelled_games=total - counts[GameStatus.CANCELLED.value])


@router.get('/capabilities')
def capabilities(response: Response, db: Session = Depends(get_db)):
    from app.services.deployment_scope import require_capability, ADMIN_READ, DeploymentUnavailable
    readable = False
    try:
        require_capability(db.get_bind(), ADMIN_READ)
        readable = True
    except DeploymentUnavailable:
        pass  # Fail closed; never grants mutation authority.

    from app.db.session import engine
    from app.services.deployment_scope import ADMIN_WRITE
    writable=False
    try:
        require_capability(engine,ADMIN_WRITE);writable=True
    except DeploymentUnavailable:pass
    response.headers['Cache-Control'] = 'no-store'
    return dict(user_directory=True, game_analytics=True, user_management=writable,
                configuration=writable, administrative_audit=readable, settings_read=readable, audit_read=readable)
