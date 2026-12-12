import os
import runpy
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError, OperationalError


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "c0a12f5e9d41_create_sports_catalog_tables.py"
)


def _run_migration_function(connection, migration: dict[str, object], name: str) -> None:
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        migration[name]()


def _assert_mysql_check_constraint_rejected(
    connection,
    statement: str,
    parameters: dict[str, object],
) -> None:
    """Assert MySQL CHECK error 3819 as exposed by SQLAlchemy/PyMySQL."""
    with pytest.raises(OperationalError) as exc_info:
        connection.execute(text(statement), parameters)

    assert exc_info.value.orig.args[0] == 3819


@pytest.fixture
def mysql_sports_catalog_schema(
    test_db_engine: Engine,
) -> Generator[Engine, None, None]:
    """Run the actual catalog migration only in an explicitly opted-in test schema."""
    if os.getenv("TEST_DB_ALLOW_SCHEMA_CHANGES", "").strip() != "YES":
        pytest.skip("Set TEST_DB_ALLOW_SCHEMA_CHANGES=YES for migration integration tests.")

    migration = runpy.run_path(str(MIGRATION_PATH))
    with test_db_engine.connect() as connection:
        existing = set(inspect(connection).get_table_names()) & {"sports", "game_formats"}
    if existing:
        pytest.fail(
            "Refusing to modify the configured test database because catalog tables "
            f"already exist: {', '.join(sorted(existing))}. Use an empty disposable schema."
        )

    try:
        with test_db_engine.begin() as connection:
            _run_migration_function(connection, migration, "upgrade")
        yield test_db_engine
    finally:
        # The preflight established that these tables did not exist before this fixture.
        with test_db_engine.begin() as connection:
            remaining = set(inspect(connection).get_table_names()) & {
                "sports",
                "game_formats",
            }
            if remaining == {"sports", "game_formats"}:
                try:
                    _run_migration_function(connection, migration, "downgrade")
                except Exception:
                    remaining = set(inspect(connection).get_table_names()) & {
                        "sports",
                        "game_formats",
                    }
                    if "game_formats" in remaining:
                        connection.exec_driver_sql("DROP TABLE game_formats")
                    if "sports" in remaining:
                        connection.exec_driver_sql("DROP TABLE sports")
                    raise
            else:
                if "game_formats" in remaining:
                    connection.exec_driver_sql("DROP TABLE game_formats")
                if "sports" in remaining:
                    connection.exec_driver_sql("DROP TABLE sports")


@pytest.mark.integration
def test_mysql_catalog_migration_creates_expected_schema(
    mysql_sports_catalog_schema: Engine,
) -> None:
    with mysql_sports_catalog_schema.connect() as connection:
        inspector = inspect(connection)
        assert {"sports", "game_formats"}.issubset(inspector.get_table_names())
        assert connection.scalar(text("SELECT COUNT(*) FROM sports")) == 0
        assert connection.scalar(text("SELECT COUNT(*) FROM game_formats")) == 0

        sports_columns = {column["name"] for column in inspector.get_columns("sports")}
        assert {
            "id",
            "name",
            "category",
            "venue_description",
            "is_active",
            "created_at",
            "updated_at",
        }.issubset(sports_columns)

        format_columns = {
            column["name"] for column in inspector.get_columns("game_formats")
        }
        assert {
            "id",
            "sport_id",
            "name",
            "min_players",
            "max_players",
            "is_active",
            "created_at",
            "updated_at",
        }.issubset(format_columns)
        assert {item["name"] for item in inspector.get_check_constraints("sports")} >= {
            "sport_category_enum"
        }
        assert {
            item["name"] for item in inspector.get_check_constraints("game_formats")
        } >= {
            "ck_game_formats_min_players_positive",
            "ck_game_formats_max_players_gte_min",
        }
        assert {
            item["name"] for item in inspector.get_unique_constraints("sports")
        } >= {"uq_sports_name"}
        assert {
            item["name"] for item in inspector.get_unique_constraints("game_formats")
        } >= {"uq_game_formats_sport_name"}
        assert {item["name"] for item in inspector.get_indexes("sports")} >= {
            "ix_sports_active_name"
        }
        assert {item["name"] for item in inspector.get_indexes("game_formats")} >= {
            "ix_game_formats_sport_active_name"
        }
        foreign_keys = inspector.get_foreign_keys("game_formats")
        assert any(
            foreign_key["referred_table"] == "sports"
            and foreign_key["options"].get("ondelete", "").upper() == "RESTRICT"
            for foreign_key in foreign_keys
        )


@pytest.mark.integration
def test_mysql_catalog_constraints_reject_invalid_rows(
    mysql_sports_catalog_schema: Engine,
) -> None:
    with mysql_sports_catalog_schema.connect() as connection:
        sport_id = str(uuid.uuid4())
        with connection.begin():
            _assert_mysql_check_constraint_rejected(
                connection,
                "INSERT INTO sports (id, name, category, venue_description) "
                "VALUES (:id, :name, :category, :venue)",
                {
                    "id": str(uuid.uuid4()),
                    "name": "Invalid category integration case",
                    "category": "INVALID",
                    "venue": "Test-only venue description",
                },
            )

            connection.execute(
                text(
                    "INSERT INTO sports (id, name, category, venue_description) "
                    "VALUES (:id, :name, :category, :venue)"
                ),
                {
                    "id": sport_id,
                    "name": "Player constraint integration case",
                    "category": "INDOOR",
                    "venue": "Test-only venue description",
                },
            )
            _assert_mysql_check_constraint_rejected(
                connection,
                "INSERT INTO game_formats "
                "(id, sport_id, name, min_players, max_players) "
                "VALUES (:id, :sport_id, :name, :minimum, :maximum)",
                {
                    "id": str(uuid.uuid4()),
                    "sport_id": sport_id,
                    "name": "Invalid minimum",
                    "minimum": 0,
                    "maximum": 4,
                },
            )
            _assert_mysql_check_constraint_rejected(
                connection,
                "INSERT INTO game_formats "
                "(id, sport_id, name, min_players, max_players) "
                "VALUES (:id, :sport_id, :name, :minimum, :maximum)",
                {
                    "id": str(uuid.uuid4()),
                    "sport_id": sport_id,
                    "name": "Invalid range",
                    "minimum": 4,
                    "maximum": 3,
                },
            )
            with pytest.raises(IntegrityError):
                connection.execute(
                    text(
                        "INSERT INTO game_formats "
                        "(id, sport_id, name, min_players, max_players) "
                        "VALUES (:id, :sport_id, :name, :minimum, :maximum)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "sport_id": str(uuid.uuid4()),
                        "name": "Missing parent sport",
                        "minimum": 2,
                        "maximum": 4,
                    },
                )

            connection.execute(
                text(
                    "INSERT INTO game_formats "
                    "(id, sport_id, name, min_players, max_players) "
                    "VALUES (:id, :sport_id, :name, :minimum, :maximum)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "sport_id": sport_id,
                    "name": "Referenced format",
                    "minimum": 2,
                    "maximum": 4,
                },
            )
            with pytest.raises(IntegrityError):
                connection.execute(
                    text("DELETE FROM sports WHERE id = :sport_id"),
                    {"sport_id": sport_id},
                )


@pytest.mark.integration
def test_mysql_collation_enforces_case_insensitive_catalog_uniqueness(
    mysql_sports_catalog_schema: Engine,
) -> None:
    with mysql_sports_catalog_schema.connect() as connection:
        sport_id = str(uuid.uuid4())
        with connection.begin():
            connection.execute(
                text(
                    "INSERT INTO sports (id, name, category, venue_description) "
                    "VALUES (:id, :name, :category, :venue)"
                ),
                {
                    "id": sport_id,
                    "name": "Case Variant Catalog Sport",
                    "category": "OUTDOOR",
                    "venue": "Test-only venue description",
                },
            )
            with pytest.raises(IntegrityError):
                connection.execute(
                    text(
                        "INSERT INTO sports (id, name, category, venue_description) "
                        "VALUES (:id, :name, :category, :venue)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "name": "case variant catalog sport",
                        "category": "INDOOR",
                        "venue": "Test-only venue description",
                    },
                )

            connection.execute(
                text(
                    "INSERT INTO game_formats "
                    "(id, sport_id, name, min_players, max_players) "
                    "VALUES (:id, :sport_id, :name, :minimum, :maximum)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "sport_id": sport_id,
                    "name": "Case Variant Format",
                    "minimum": 2,
                    "maximum": 4,
                },
            )
            with pytest.raises(IntegrityError):
                connection.execute(
                    text(
                        "INSERT INTO game_formats "
                        "(id, sport_id, name, min_players, max_players) "
                        "VALUES (:id, :sport_id, :name, :minimum, :maximum)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "sport_id": sport_id,
                        "name": "case variant format",
                        "minimum": 3,
                        "maximum": 5,
                    },
                )


@pytest.mark.integration
def test_mysql_catalog_migration_downgrade_removes_its_tables(
    mysql_sports_catalog_schema: Engine,
) -> None:
    migration = runpy.run_path(str(MIGRATION_PATH))
    with mysql_sports_catalog_schema.begin() as connection:
        _run_migration_function(connection, migration, "downgrade")
        assert not ({"sports", "game_formats"} & set(inspect(connection).get_table_names()))

        _run_migration_function(connection, migration, "upgrade")
        assert {"sports", "game_formats"}.issubset(inspect(connection).get_table_names())
