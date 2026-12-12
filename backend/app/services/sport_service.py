from app.models.sport import GameFormat, Sport
from app.repositories.sport_repository import SportRepository


class SportNotFoundError(Exception):
    """Raised when a requested sport is missing or inactive."""


class SportCatalogService:
    """Application logic for read-only catalog access."""

    def __init__(self, repository: SportRepository) -> None:
        self.repository = repository

    def list_active_sports(self) -> list[Sport]:
        return self.repository.list_active_with_formats()

    def list_active_formats(self, sport_id: str) -> list[GameFormat]:
        if self.repository.get_active(sport_id) is None:
            raise SportNotFoundError
        return self.repository.list_active_formats(sport_id)
