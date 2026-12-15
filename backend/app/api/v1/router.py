from fastapi import APIRouter, Depends
from app.api.deployment import require_inspection_scope
from app.api.v1.admin import router as admin_router
from app.api.v1.student_commitments import router as student_commitments_router

from app.api.v1.auth import router as auth_router
from app.api.v1.games import router as games_router
from app.api.v1.sports import router as sports_router
from app.api.v1.leave_recovery import router as leave_recovery_router
from app.api.v1.waitlist import router as waitlist_router
from app.api.v1.ownership import router as ownership_router
from app.api.v1.restrictions import router as restrictions_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.attendance import router as attendance_router

api_router = APIRouter(dependencies=[Depends(require_inspection_scope)])
api_router.include_router(student_commitments_router)
api_router.include_router(admin_router)
api_router.include_router(auth_router)
api_router.include_router(sports_router)
api_router.include_router(games_router)
api_router.include_router(leave_recovery_router)
api_router.include_router(waitlist_router)
api_router.include_router(ownership_router)
api_router.include_router(restrictions_router)
api_router.include_router(notifications_router)
api_router.include_router(attendance_router)

