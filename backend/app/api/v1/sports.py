from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.sport_repository import SportRepository
from app.schemas.sport import GameFormatCatalogResponse, SportCatalogResponse
from app.services.sport_service import SportCatalogService, SportNotFoundError

router = APIRouter(prefix="/sports", tags=["sports"])
catalog_reader = require_roles(
    UserRole.STUDENT,
    UserRole.SPORTS_COORDINATOR,
    UserRole.ADMINISTRATOR,
)


def get_catalog_service(db: Session = Depends(get_db)) -> SportCatalogService:
    return SportCatalogService(SportRepository(db))


@router.get(
    "",
    response_model=list[SportCatalogResponse],
    summary="List active sports and game formats",
)
def list_sports(
    service: SportCatalogService = Depends(get_catalog_service),
    _current_user: User = Depends(catalog_reader),
) -> list[SportCatalogResponse]:
    return service.list_active_sports()


@router.get(
    "/{sport_id}/formats",
    response_model=list[GameFormatCatalogResponse],
    summary="List active formats for an active sport",
    responses={404: {"description": "Sport not found."}},
)
def list_sport_formats(
    sport_id: str,
    service: SportCatalogService = Depends(get_catalog_service),
    _current_user: User = Depends(catalog_reader),
) -> list[GameFormatCatalogResponse]:
    try:
        return service.list_active_formats(sport_id)
    except SportNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sport not found.",
        ) from exc
