"""Prepare Undo Leave history; no legacy data backfill.

Requires owner-approved deployment after live schema verification, tested first
on the dedicated test database. MySQL DDL is not transactionally reversible.
Keep writers stopped throughout deployment and verification.
"""
from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "f26c4a01b903"
down_revision = "d4c7a9b21e60"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint("uq_participation_event_scope", "game_participation_events",
                                ["game_id", "participant_id", "id"])
    op.drop_constraint("game_participation_event_type_enum", "game_participation_events", type_="check")
    op.create_check_constraint("game_participation_event_type_enum", "game_participation_events",
                               "event_type IN ('JOINED','LEFT','UNDO_LEFT')")
    op.create_table(
        "leave_recovery_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("game_id", sa.String(36), nullable=False),
        sa.Column("participant_id", sa.String(36), nullable=False),
        sa.Column("leave_event_id", sa.String(36), nullable=False),
        sa.Column("actor_user_id", sa.String(36), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("outcome", sa.String(40), nullable=False),
        sa.Column("occurred_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.UniqueConstraint("actor_user_id", "request_id", name="uq_recovery_actor_request"),
        sa.ForeignKeyConstraint(["game_id", "participant_id", "leave_event_id"],
            ["game_participation_events.game_id", "game_participation_events.participant_id", "game_participation_events.id"],
            name="fk_recovery_leave_scope", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_recovery_actor", ondelete="RESTRICT"),
        mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_recovery_game_time", "leave_recovery_attempts", ["game_id", "occurred_at"])


def downgrade():
    if op.get_context().as_sql:
        raise CommandError("Offline downgrade refused: recovery history must be inspected online.")
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT EXISTS(SELECT 1 FROM leave_recovery_attempts)")) or connection.scalar(
        sa.text("SELECT EXISTS(SELECT 1 FROM game_participation_events WHERE event_type = 'UNDO_LEFT')")
    ):
        raise CommandError("Downgrade refused: preserve recovery attempts and participation history. Use a forward fix.")
    op.drop_index("ix_recovery_game_time", table_name="leave_recovery_attempts")
    op.drop_table("leave_recovery_attempts")
    op.drop_constraint("game_participation_event_type_enum", "game_participation_events", type_="check")
    op.create_check_constraint("game_participation_event_type_enum", "game_participation_events", "event_type IN ('JOINED','LEFT')")
    op.drop_constraint("uq_participation_event_scope", "game_participation_events", type_="unique")
