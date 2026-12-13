"""add fixed slot engine, reservations and participation audit

Revision ID: d4c7a9b21e60
Revises: b91f65d2c4a8
Create Date: 2026-12-13

Legacy games retain NULL slot metadata. Booking is guarded in the application
while any active legacy game has no known actual end/slot mapping.
"""
from typing import Sequence, Union

from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from uuid import uuid4

revision: str = "d4c7a9b21e60"
down_revision: Union[str, Sequence[str], None] = "b91f65d2c4a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_context().as_sql:
        raise CommandError(
            "Offline upgrade SQL is refused: this revision requires an online LEFT-participant "
            "data preflight. Stop application writers and run the migration online."
        )
    bind = op.get_bind()
    # This must run before the first DDL because MySQL DDL implicitly commits.
    # It is safe only while application writers are stopped; it is not a lock.
    left_count = bind.execute(
        sa.text("SELECT COUNT(*) FROM game_participants WHERE status = 'LEFT'")
    ).scalar_one()
    if left_count:
        raise CommandError(
            f"Cannot backfill participation history: {left_count} legacy LEFT participant(s) "
            "have no trustworthy leave timestamp. Stop all writers and resolve them through an "
            "approved history-preserving plan before applying this revision."
        )

    op.create_table(
        "college_time_slots",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("slot_code", sa.String(13), nullable=False),
        sa.Column("campus_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("cancellation_reason", sa.String(1000), nullable=True),
        sa.Column("cancelled_by", sa.String(36), nullable=True),
        sa.Column("cancelled_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint("end_time > start_time", name="ck_college_time_slots_positive_interval"),
        sa.CheckConstraint("status IN ('AVAILABLE','RESERVED','CANCELLED')", name="college_time_slot_status_enum"),
        sa.ForeignKeyConstraint(["cancelled_by"], ["users.id"], name="fk_college_time_slots_cancelled_by_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slot_code", name="uq_college_time_slots_code"),
        sa.UniqueConstraint("campus_date", "start_time", name="uq_college_time_slots_date_start"),
        mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_college_time_slots_date_status", "college_time_slots", ["campus_date", "status"])

    op.add_column("games", sa.Column("starting_slot_id", sa.String(36), nullable=True))
    op.add_column("games", sa.Column("booked_slot_count", sa.Integer(), nullable=True))
    op.add_column("games", sa.Column("extension_minutes", sa.Integer(), nullable=True))
    op.add_column("games", sa.Column("actual_end_at", mysql.DATETIME(fsp=6), nullable=True))
    op.create_foreign_key("fk_games_starting_slot", "games", "college_time_slots", ["starting_slot_id"], ["id"], ondelete="RESTRICT")
    op.create_check_constraint("ck_games_extension_minutes", "games", "extension_minutes IS NULL OR extension_minutes IN (0,15,30,45)")
    op.create_check_constraint(
        "ck_games_booked_slot_count", "games",
        "(extension_minutes IS NULL AND booked_slot_count IS NULL) OR "
        "(extension_minutes = 0 AND booked_slot_count = 1) OR "
        "(extension_minutes IN (15,30,45) AND booked_slot_count = 2)",
    )
    op.create_check_constraint(
        "ck_games_slot_schedule_consistent", "games",
        "(starting_slot_id IS NULL AND actual_end_at IS NULL AND extension_minutes IS NULL AND booked_slot_count IS NULL) OR "
        "(starting_slot_id IS NOT NULL AND actual_end_at > scheduled_start_at AND extension_minutes IS NOT NULL AND booked_slot_count IS NOT NULL)",
    )

    op.create_table(
        "game_slot_reservations",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("game_id", sa.String(36), nullable=False),
        sa.Column("slot_id", sa.String(36), nullable=False),
        sa.Column("reserved_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("released_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("release_reason", sa.String(1000), nullable=True),
        sa.Column("active_slot_id", sa.String(36), nullable=True),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_game_slot_reservations_game", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["slot_id"], ["college_time_slots.id"], name="fk_game_slot_reservations_slot", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["active_slot_id"], ["college_time_slots.id"], name="fk_game_slot_reservations_active_slot", ondelete="RESTRICT"),
        sa.CheckConstraint(
            "(released_at IS NULL AND active_slot_id = slot_id) OR "
            "(released_at IS NOT NULL AND active_slot_id IS NULL)",
            name="ck_game_slot_reservations_active_state",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_slot_id", name="uq_game_slot_reservations_active_slot"),
        sa.UniqueConstraint("game_id", "slot_id", "reserved_at", name="uq_game_slot_reservations_history"),
        mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_game_slot_reservations_game", "game_slot_reservations", ["game_id", "released_at"])

    op.create_table(
        "game_participation_events",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("game_id", sa.String(36), nullable=False),
        sa.Column("participant_id", sa.String(36), nullable=False),
        sa.Column("actor_user_id", sa.String(36), nullable=True),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("previous_status", sa.String(16), nullable=True),
        sa.Column("new_status", sa.String(16), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("occurred_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint("event_type IN ('JOINED','LEFT')", name="game_participation_event_type_enum"),
        sa.CheckConstraint("previous_status IS NULL OR previous_status IN ('CONFIRMED','LEFT')", name="game_participation_previous_status_enum"),
        sa.CheckConstraint("new_status IN ('CONFIRMED','LEFT')", name="game_participation_new_status_enum"),
        sa.CheckConstraint("sequence_number > 0", name="ck_game_participation_sequence_positive"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_game_participation_events_game", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_game_participation_events_actor", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["game_id", "participant_id"], ["game_participants.game_id", "game_participants.id"], name="fk_game_participation_events_game_participant", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("participant_id", "sequence_number", name="uq_game_participation_event_sequence"),
        mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_game_participation_events_game_time", "game_participation_events", ["game_id", "occurred_at"])

    # Every preexisting participant row was created CONFIRMED by the old game
    # creation transaction. created_at is the only trustworthy timestamp; the
    # actor is the participant user. No historical LEFT transition is invented.
    participants = bind.execute(sa.text(
        "SELECT game_id, id, user_id, created_at FROM game_participants"
    )).mappings().all()
    if participants:
        bind.execute(
            sa.table(
                "game_participation_events",
                sa.column("id"), sa.column("game_id"), sa.column("participant_id"),
                sa.column("actor_user_id"), sa.column("event_type"), sa.column("previous_status"),
                sa.column("new_status"), sa.column("sequence_number"), sa.column("occurred_at"),
            ).insert(),
            [{
                "id": str(uuid4()), "game_id": row["game_id"], "participant_id": row["id"],
                "actor_user_id": row["user_id"], "event_type": "JOINED", "previous_status": None,
                "new_status": "CONFIRMED", "sequence_number": 1, "occurred_at": row["created_at"],
            } for row in participants],
        )


def downgrade() -> None:
    if op.get_context().as_sql:
        raise CommandError("Offline downgrade is refused because the required data-safety guards need a live connection.")
    bind = op.get_bind()
    checks = {
        "college_time_slots": "SELECT COUNT(*) FROM college_time_slots",
        "game_slot_reservations": "SELECT COUNT(*) FROM game_slot_reservations",
        "game_participation_events": "SELECT COUNT(*) FROM game_participation_events",
        "mapped games": "SELECT COUNT(*) FROM games WHERE starting_slot_id IS NOT NULL",
    }
    populated = {
        name: int(bind.execute(sa.text(query)).scalar_one())
        for name, query in checks.items()
    }
    populated = {name: count for name, count in populated.items() if count}
    if populated:
        details = ", ".join(f"{name}={count}" for name, count in sorted(populated.items()))
        raise CommandError(
            "Downgrade refused before destructive DDL because Milestone 4B data exists: "
            f"{details}. Preserve or explicitly archive this data before rollback."
        )
    op.drop_index("ix_game_participation_events_game_time", table_name="game_participation_events")
    op.drop_table("game_participation_events")
    op.drop_index("ix_game_slot_reservations_game", table_name="game_slot_reservations")
    op.drop_table("game_slot_reservations")
    op.drop_constraint("ck_games_booked_slot_count", "games", type_="check")
    op.drop_constraint("ck_games_extension_minutes", "games", type_="check")
    op.drop_constraint("ck_games_slot_schedule_consistent", "games", type_="check")
    op.drop_constraint("fk_games_starting_slot", "games", type_="foreignkey")
    op.drop_column("games", "actual_end_at")
    op.drop_column("games", "extension_minutes")
    op.drop_column("games", "booked_slot_count")
    op.drop_column("games", "starting_slot_id")
    op.drop_index("ix_college_time_slots_date_status", table_name="college_time_slots")
    op.drop_table("college_time_slots")
