from collections.abc import Generator
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import ForeignKeyConstraint, create_engine, event, select, text
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.types import UTCDateTime
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.models.game import Game, GameLifecycleEvent, GameParticipant
from app.models.sport import GameFormat, Sport
from app.models.user import User


@pytest.fixture
def game_session() -> Generator[Session, None, None]:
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


def _game_fixture(session: Session) -> tuple[Game, User, User]:
    creator = User(
        full_name="Game Creator",
        email="creator@kletech.ac.in",
        password_hash=hash_password("CreatorPassword2026"),
        role=UserRole.STUDENT,
    )
    participant_user = User(
        full_name="Game Participant",
        email="participant@kletech.ac.in",
        password_hash=hash_password("ParticipantPassword2026"),
        role=UserRole.STUDENT,
    )
    sport = Sport(
        name="Model Test Sport",
        category="INDOOR",
        venue_description="College-provided venue description",
    )
    game_format = GameFormat(
        sport=sport,
        name="Developer Configured Format",
        min_players=2,
        max_players=8,
    )
    game = Game(
        creator=creator,
        game_format=game_format,
        scheduled_start_at=datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc),
        venue_description="College-provided descriptive venue",
        target_player_count=4,
    )
    session.add_all([game, participant_user])
    session.flush()
    return game, creator, participant_user


def test_game_participant_and_lifecycle_relationships(game_session: Session) -> None:
    game, creator, participant_user = _game_fixture(game_session)
    participant = GameParticipant(game=game, user=participant_user)
    game_session.add(participant)
    game_session.flush()
    event_record = GameLifecycleEvent(
        game=game,
        participant_id=participant.id,
        actor=creator,
        event_type="GAME_CREATED",
        to_status=GameStatus.CONFIRMED,
        reason="Initial creation",
    )
    game_session.add_all([participant, event_record])
    game_session.commit()
    game_session.refresh(game)

    assert game.id and len(game.id) == 36
    assert game.status is GameStatus.CONFIRMED
    assert game.game_format.sport.name == "Model Test Sport"
    assert game.venue_description == "College-provided descriptive venue"
    assert game.scheduled_start_at.tzinfo is timezone.utc
    assert game.scheduled_start_at.microsecond == 0
    assert game.created_at.tzinfo is timezone.utc
    assert participant.status is ParticipantStatus.CONFIRMED
    assert game.participants == [participant]
    assert game.lifecycle_events == [event_record]
    assert event_record.participant is participant
    assert event_record.occurred_at.tzinfo is timezone.utc


def test_participant_history_uses_one_record_and_retains_audit_events(
    game_session: Session,
) -> None:
    game, creator, participant_user = _game_fixture(game_session)
    participant = GameParticipant(game=game, user=participant_user)
    game_session.add(participant)
    game_session.commit()
    original_id = participant.id

    participant.status = ParticipantStatus.LEFT
    game_session.add(
        GameLifecycleEvent(
            game=game,
            participant_id=participant.id,
            actor=participant_user,
            event_type="PARTICIPANT_LEFT",
            reason="Voluntary leave",
        )
    )
    game_session.commit()
    participant.status = ParticipantStatus.CONFIRMED
    game_session.add(
        GameLifecycleEvent(
            game=game,
            participant_id=participant.id,
            actor=creator,
            event_type="PARTICIPATION_RESTORED",
        )
    )
    game_session.commit()

    assert participant.id == original_id
    assert participant.status is ParticipantStatus.CONFIRMED
    assert game_session.scalar(
        select(GameParticipant).where(GameParticipant.game_id == game.id)
    ) is participant
    assert len(game.lifecycle_events) == 2


def test_duplicate_participant_for_game_is_rejected(game_session: Session) -> None:
    game, _, participant_user = _game_fixture(game_session)
    game_session.add(GameParticipant(game=game, user=participant_user))
    game_session.commit()

    game_session.add(GameParticipant(game=game, user=participant_user))
    with pytest.raises(IntegrityError):
        game_session.commit()
    game_session.rollback()


def test_invalid_game_status_is_rejected_by_database_check(game_session: Session) -> None:
    game, _, _ = _game_fixture(game_session)
    game_session.commit()

    with pytest.raises(IntegrityError):
        game_session.execute(
            text("UPDATE games SET status = 'NOT_A_GAME_STATUS' WHERE id = :game_id"),
            {"game_id": game.id},
        )
        game_session.commit()
    game_session.rollback()


def test_invalid_participant_status_is_rejected_by_database_check(
    game_session: Session,
) -> None:
    game, _, participant_user = _game_fixture(game_session)
    participant = GameParticipant(game=game, user=participant_user)
    game_session.add(participant)
    game_session.commit()

    with pytest.raises(IntegrityError):
        game_session.execute(
            text(
                "UPDATE game_participants SET status = 'NOT_A_PARTICIPANT_STATUS' "
                "WHERE id = :participant_id"
            ),
            {"participant_id": participant.id},
        )
        game_session.commit()
    game_session.rollback()


def test_nonpositive_target_count_is_rejected_by_database_check(
    game_session: Session,
) -> None:
    game, _, _ = _game_fixture(game_session)
    game_session.commit()

    with pytest.raises(IntegrityError):
        game_session.execute(
            text("UPDATE games SET target_player_count = 0 WHERE id = :game_id"),
            {"game_id": game.id},
        )
        game_session.commit()
    game_session.rollback()


def test_foreign_keys_and_restrict_deletion_preserve_history(game_session: Session) -> None:
    game, creator, participant_user = _game_fixture(game_session)
    participant = GameParticipant(game=game, user=participant_user)
    event_record = GameLifecycleEvent(
        game=game,
        actor=creator,
        event_type="GAME_CREATED",
        to_status=GameStatus.CONFIRMED,
    )
    game_session.add_all([participant, event_record])
    game_session.commit()

    game_session.delete(game)
    with pytest.raises(IntegrityError):
        game_session.commit()
    game_session.rollback()

    assert game_session.get(Game, game.id) is not None
    assert game_session.get(GameParticipant, participant.id) is not None
    assert game_session.get(GameLifecycleEvent, event_record.id) is not None


def test_missing_game_format_foreign_key_is_rejected(game_session: Session) -> None:
    _, creator, _ = _game_fixture(game_session)
    game_session.add(
        Game(
            creator=creator,
            game_format_id="missing-format-id",
            scheduled_start_at=datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc),
            target_player_count=4,
        )
    )

    with pytest.raises(IntegrityError):
        game_session.commit()
    game_session.rollback()


def test_lifecycle_event_cannot_reference_participant_from_another_game(
    game_session: Session,
) -> None:
    first_game, creator, first_user = _game_fixture(game_session)
    second_game = Game(
        creator=creator,
        game_format=first_game.game_format,
        scheduled_start_at=datetime(2027, 1, 3, 12, 0, tzinfo=timezone.utc),
        target_player_count=4,
    )
    first_participant = GameParticipant(game=first_game, user=first_user)
    second_participant = GameParticipant(game=second_game, user=creator)
    game_session.add_all([second_game, first_participant, second_participant])
    game_session.flush()

    game_session.add(
        GameLifecycleEvent(
            game_id=first_game.id,
            participant_id=second_participant.id,
            event_type="PARTICIPANT_LEFT",
        )
    )
    with pytest.raises(IntegrityError):
        game_session.commit()
    game_session.rollback()


def test_lifecycle_event_allows_null_participant_reference(
    game_session: Session,
) -> None:
    game, _, _ = _game_fixture(game_session)
    event_record = GameLifecycleEvent(
        game=game,
        participant_id=None,
        event_type="GAME_CREATED",
        to_status=GameStatus.CONFIRMED,
    )
    game_session.add(event_record)
    game_session.commit()

    assert event_record.participant_id is None
    assert event_record.participant is None


def test_game_schema_has_expected_constraints_indexes_and_mysql_precision() -> None:
    game_table = Game.__table__
    participant_table = GameParticipant.__table__
    event_table = GameLifecycleEvent.__table__

    assert {
        "uq_game_participants_game_user",
        "uq_game_participants_game_id_id",
    } == {
        constraint.name
        for constraint in participant_table.constraints
        if constraint.name and constraint.__class__.__name__ == "UniqueConstraint"
    }
    assert "ck_games_target_player_positive" in {
        constraint.name for constraint in game_table.constraints
    }
    assert {index.name for index in game_table.indexes} == {
        "ix_games_status_scheduled_start",
        "ix_games_creator_status",
    }
    assert "ix_game_participants_game_status" in {
        index.name for index in participant_table.indexes
    }
    assert "ix_game_lifecycle_events_game_time" in {
        index.name for index in event_table.indexes
    }
    assert "ix_game_lifecycle_events_participant_time" in {
        index.name for index in event_table.indexes
    }
    assert "ix_game_lifecycle_events_game_participant" in {
        index.name for index in event_table.indexes
    }
    participant_scope_fk = next(
        constraint
        for constraint in event_table.constraints
        if isinstance(constraint, ForeignKeyConstraint)
        and constraint.name == "fk_game_lifecycle_events_game_participant"
    )
    assert [column.name for column in participant_scope_fk.columns] == [
        "game_id",
        "participant_id",
    ]
    assert [element.column.name for element in participant_scope_fk.elements] == [
        "game_id",
        "id",
    ]

    for table in (game_table, participant_table, event_table):
        for column in table.columns:
            if isinstance(column.type, UTCDateTime):
                assert column.type.fsp == 6
                assert column.type.compile(dialect=mysql.dialect()) == "DATETIME(6)"


def test_game_migration_is_chained_and_compiles_expected_mysql_ddl() -> None:
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "e64fd6f1ab21_create_game_domain_tables.py"
    )
    spec = spec_from_file_location("game_domain_migration", migration_path)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    assert migration.revision == "e64fd6f1ab21"
    assert migration.down_revision == "c0a12f5e9d41"

    output = StringIO()
    context = MigrationContext.configure(
        dialect=mysql.dialect(),
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()
    ddl = output.getvalue()

    for table_name in ("games", "game_participants", "game_lifecycle_events"):
        assert f"CREATE TABLE {table_name}" in ddl
    for column_name in (
        "scheduled_start_at",
        "created_at",
        "updated_at",
        "occurred_at",
    ):
        assert f"{column_name} DATETIME(6)" in ddl
    assert "uq_game_participants_game_user" in ddl
    assert "ck_games_target_player_positive" in ddl
    assert "fk_games_creator_id_users" in ddl
    assert "ix_game_lifecycle_events_game_time" in ddl

def test_corrective_migration_compiles_mysql_upgrade_and_downgrade() -> None:
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "a7b314e2605d_enforce_game_participant_audit_scope.py"
    )
    spec = spec_from_file_location("game_audit_scope_migration", migration_path)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    assert migration.revision == "a7b314e2605d"
    assert migration.down_revision == "e64fd6f1ab21"

    upgrade_output = StringIO()
    upgrade_context = MigrationContext.configure(
        dialect=mysql.dialect(),
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )
    with Operations.context(upgrade_context):
        migration.upgrade()
    upgrade_ddl = upgrade_output.getvalue()

    assert "UNIQUE (game_id, id)" in upgrade_ddl
    assert "FOREIGN KEY(game_id, participant_id)" in upgrade_ddl
    assert "REFERENCES game_participants (game_id, id)" in upgrade_ddl
    assert "ON DELETE RESTRICT" in upgrade_ddl
    assert "ix_game_lifecycle_events_game_participant" in upgrade_ddl

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect=mysql.dialect(),
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        migration.downgrade()
    downgrade_ddl = downgrade_output.getvalue()

    assert "DROP FOREIGN KEY fk_game_lifecycle_events_game_participant" in downgrade_ddl
    assert "FOREIGN KEY(participant_id)" in downgrade_ddl
    assert "DROP INDEX ix_game_lifecycle_events_game_participant" in downgrade_ddl
    assert "DROP INDEX uq_game_participants_game_id_id" in downgrade_ddl


def test_game_and_participant_status_enums_have_only_approved_values() -> None:
    assert {status.value for status in GameStatus} == {
        "CONFIRMED",
        "IN_PROGRESS",
        "COMPLETED",
        "CANCELLED",
        "CLOSED",
        "ENDED_EARLY",
    }
    assert {status.value for status in ParticipantStatus} == {"CONFIRMED", "LEFT"}
