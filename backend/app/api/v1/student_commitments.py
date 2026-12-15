from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import require_student
from app.db.session import get_db
from app.models.user import User
from app.schemas.student_commitments import StudentSchedule, StudentWaitlist
from app.services.student_commitments import StudentCommitmentsService, InvalidStudentCursor

router = APIRouter(prefix='/students/me', tags=['student commitments'])


def personal_page(db, actor, kind, limit, cursor, response):
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Vary'] = 'Authorization'
    try:
        return StudentCommitmentsService(db).page(actor.id, kind, limit=limit, cursor=cursor)
    except InvalidStudentCursor as exc:
        raise HTTPException(422, str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, 'Your personal games could not be loaded. Please refresh.') from exc


@router.get('/schedule', response_model=StudentSchedule, summary='Read my confirmed active-game schedule')
def schedule(response: Response, db: Session = Depends(get_db), actor: User = Depends(require_student),
             limit: Annotated[int, Query(ge=1, le=50)] = 10,
             cursor: Annotated[str | None, Query(max_length=1024)] = None):
    return personal_page(db, actor, 'schedule', limit, cursor, response)


@router.get('/waitlist', response_model=StudentWaitlist, summary='Read my recorded upcoming waitlist entries')
def waitlist(response: Response, db: Session = Depends(get_db), actor: User = Depends(require_student),
             limit: Annotated[int, Query(ge=1, le=50)] = 10,
             cursor: Annotated[str | None, Query(max_length=1024)] = None):
    return personal_page(db, actor, 'waitlist', limit, cursor, response)
