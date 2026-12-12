from pydantic import BaseModel, ConfigDict

from app.models.enums import SportCategory


class GameFormatCatalogResponse(BaseModel):
    """Public representation of an active game format."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    min_players: int
    max_players: int


class SportCatalogResponse(BaseModel):
    """Public representation of an active sport and its active formats."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    category: SportCategory
    venue_description: str
    game_formats: list[GameFormatCatalogResponse]
