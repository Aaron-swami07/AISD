from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.models.enums import SportCategory, UserRole
from app.models.sport import GameFormat, Sport
from app.models.user import User


@pytest.fixture
def catalog_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def catalog_api_env(monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "sports-catalog-tests-jwt-signing-secret-key")
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "HS256")
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = testing_session()

    def override_get_db() -> Generator[Session, None, None]:
        yield session

    from app.main import app

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield session
    finally:
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _sport(
    name: str = "Catalog Test Sport",
    *,
    category: SportCategory = SportCategory.INDOOR,
    is_active: bool = True,
) -> Sport:
    return Sport(
        name=name,
        category=category,
        venue_description="Descriptive campus location for tests",
        is_active=is_active,
    )


def _format(
    sport: Sport,
    name: str = "Test Format",
    *,
    min_players: int = 2,
    max_players: int = 4,
    is_active: bool = True,
) -> GameFormat:
    return GameFormat(
        sport=sport,
        name=name,
        min_players=min_players,
        max_players=max_players,
        is_active=is_active,
    )


def test_sport_model_supports_both_categories_and_uuid_timestamps(
    catalog_session: Session,
) -> None:
    indoor = _sport(category=SportCategory.INDOOR)
    outdoor = _sport("Outdoor Catalog Test Sport", category=SportCategory.OUTDOOR)
    catalog_session.add_all([indoor, outdoor])
    catalog_session.commit()
    catalog_session.refresh(indoor)

    assert len(indoor.id) == 36
    assert indoor.category is SportCategory.INDOOR
    assert outdoor.category is SportCategory.OUTDOOR
    assert indoor.is_active is True
    assert indoor.created_at is not None
    assert indoor.updated_at is not None


def test_game_format_model_links_to_sport_and_has_player_limits(
    catalog_session: Session,
) -> None:
    sport = _sport()
    game_format = _format(sport)
    catalog_session.add(sport)
    catalog_session.commit()
    catalog_session.refresh(game_format)

    assert len(game_format.id) == 36
    assert game_format.sport_id == sport.id
    assert game_format.sport.id == sport.id
    assert (game_format.min_players, game_format.max_players) == (2, 4)
    assert game_format.created_at is not None
    assert game_format.updated_at is not None


@pytest.mark.parametrize(
    ("min_players", "max_players"),
    [(0, 4), (-1, 4), (3, 2)],
)
def test_game_format_database_constraints_reject_invalid_player_limits(
    catalog_session: Session,
    min_players: int,
    max_players: int,
) -> None:
    sport = _sport()
    catalog_session.add(sport)
    catalog_session.flush()
    catalog_session.add(
        _format(sport, min_players=min_players, max_players=max_players)
    )

    with pytest.raises(IntegrityError):
        catalog_session.commit()
    catalog_session.rollback()


def test_sport_name_and_per_sport_format_name_are_unique(
    catalog_session: Session,
) -> None:
    first_sport = _sport()
    catalog_session.add(first_sport)
    catalog_session.commit()
    catalog_session.add(_sport())
    with pytest.raises(IntegrityError):
        catalog_session.commit()
    catalog_session.rollback()

    catalog_session.add(_format(first_sport, name="Shared Format Name"))
    catalog_session.commit()
    catalog_session.add(_format(first_sport, name="Shared Format Name"))
    with pytest.raises(IntegrityError):
        catalog_session.commit()
    catalog_session.rollback()

    second_sport = _sport("Second Catalog Test Sport")
    catalog_session.add(second_sport)
    catalog_session.flush()
    catalog_session.add(_format(second_sport, name="Shared Format Name"))
    catalog_session.commit()


def test_invalid_sport_category_is_rejected_by_database(
    catalog_session: Session,
) -> None:
    with pytest.raises(IntegrityError):
        catalog_session.execute(
            text(
                "INSERT INTO sports (id, name, category, venue_description) "
                "VALUES ('invalid-category-id', 'Invalid Category', 'INVALID', 'Test venue')"
            )
        )
    catalog_session.rollback()


def test_sport_cannot_be_deleted_while_formats_reference_it(
    catalog_session: Session,
) -> None:
    sport = _sport()
    catalog_session.add(sport)
    catalog_session.flush()
    catalog_session.add(_format(sport))
    catalog_session.commit()

    catalog_session.delete(sport)
    with pytest.raises(IntegrityError):
        catalog_session.commit()
    catalog_session.rollback()


def _token_for_role(session: Session, role: UserRole) -> str:
    user = User(
        full_name=f"{role.value.title()} Reader",
        email=f"{role.value.lower()}@kletech.ac.in",
        password_hash="test-only-hash",
        role=role,
        is_email_verified=True,
        is_active=True,
    )
    session.add(user)
    session.commit()
    token, _expires_in = create_access_token(subject=user.id, role=role)
    return token


def test_catalog_api_requires_authentication_and_all_existing_roles_can_read(
    client: TestClient,
    catalog_api_env: Session,
) -> None:
    session = catalog_api_env
    assert client.get("/api/v1/sports").status_code == 401

    for role in UserRole:
        token = _token_for_role(session, role)
        response = client.get(
            "/api/v1/sports",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        assert response.json() == []


def test_catalog_formats_require_authentication(
    client: TestClient,
    catalog_api_env: Session,
) -> None:
    response = client.get(
        "/api/v1/sports/00000000-0000-0000-0000-000000000000/formats"
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication credentials were not provided."}
    assert response.headers["www-authenticate"] == "Bearer"


def test_catalog_api_returns_only_active_sports_and_formats(
    client: TestClient,
    catalog_api_env: Session,
) -> None:
    session = catalog_api_env
    active_sport = _sport(category=SportCategory.OUTDOOR)
    active_format = _format(active_sport, name="Active Format", min_players=3, max_players=8)
    inactive_format = _format(active_sport, name="Inactive Format", is_active=False)
    inactive_sport = _sport("Inactive Catalog Test Sport", is_active=False)
    inactive_sport_format = _format(inactive_sport, name="Hidden Format")
    session.add_all([active_sport, active_format, inactive_format, inactive_sport_format])
    session.commit()
    token = _token_for_role(session, UserRole.STUDENT)
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/v1/sports", headers=headers)
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": active_sport.id,
            "name": active_sport.name,
            "category": "OUTDOOR",
            "venue_description": active_sport.venue_description,
            "game_formats": [
                {
                    "id": active_format.id,
                    "name": "Active Format",
                    "min_players": 3,
                    "max_players": 8,
                }
            ],
        }
    ]

    formats_response = client.get(
        f"/api/v1/sports/{active_sport.id}/formats", headers=headers
    )
    assert formats_response.status_code == 200
    assert [row["name"] for row in formats_response.json()] == ["Active Format"]

    inactive_response = client.get(
        f"/api/v1/sports/{inactive_sport.id}/formats", headers=headers
    )
    assert inactive_response.status_code == 404


def test_active_sport_without_active_formats_returns_empty_lists(
    client: TestClient,
    catalog_api_env: Session,
) -> None:
    session = catalog_api_env
    sport = _sport("Sport Without Formats")
    session.add(sport)
    session.commit()
    token = _token_for_role(session, UserRole.STUDENT)
    headers = {"Authorization": f"Bearer {token}"}

    sports_response = client.get("/api/v1/sports", headers=headers)
    assert sports_response.status_code == 200
    assert sports_response.json()[0]["game_formats"] == []

    formats_response = client.get(
        f"/api/v1/sports/{sport.id}/formats", headers=headers
    )
    assert formats_response.status_code == 200
    assert formats_response.json() == []


def test_empty_catalog_and_read_only_routes(
    client: TestClient,
    catalog_api_env: Session,
) -> None:
    session = catalog_api_env
    token = _token_for_role(session, UserRole.ADMINISTRATOR)
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/sports", headers=headers).json() == []
    assert client.get(
        "/api/v1/sports/00000000-0000-0000-0000-000000000000/formats",
        headers=headers,
    ).status_code == 404
    assert client.post("/api/v1/sports", headers=headers, json={}).status_code == 405
