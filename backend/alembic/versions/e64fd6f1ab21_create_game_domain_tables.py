"""create foundational game domain tables

Revision ID: e64fd6f1ab21
Revises: c0a12f5e9d41
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# revision identifiers, used by Alembic.
revision: str = "e64fd6f1ab21"
down_revision: Union[str, Sequence[str], None] = "c0a12f5e9d41"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "games",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("creator_id", sa.String(length=36), nullable=False),
        sa.Column("game_format_id", sa.String(length=36), nullable=False),
        sa.Column("scheduled_start_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("venue_description", sa.String(length=500), nullable=True),
        sa.Column("target_player_count", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "CONFIRMED",
                "IN_PROGRESS",
                "COMPLETED",
                "CANCELLED",
                "CLOSED",
                "ENDED_EARLY",
                name="game_status_enum",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint(
            "target_player_count > 0", name="ck_games_target_player_positive"
        ),
        sa.ForeignKeyConstraint(
            ["creator_id"],
            ["users.id"],
            name="fk_games_creator_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["game_format_id"],
            ["game_formats.id"],
            name="fk_games_game_format_id_game_formats",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_games_status_scheduled_start",
        "games",
        ["status", "scheduled_start_at"],
        unique=False,
    )
    op.create_index(
        "ix_games_creator_status", "games", ["creator_id", "status"], unique=False
    )

    op.create_table(
        "game_participants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("game_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "CONFIRMED",
                "LEFT",
                name="participant_status_enum",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name="fk_game_participants_game_id_games",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_game_participants_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "game_id", "user_id", name="uq_game_participants_game_user"
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_game_participants_game_status",
        "game_participants",
        ["game_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_game_participants_user_status",
        "game_participants",
        ["user_id", "status"],
        unique=False,
    )

    op.create_table(
        "game_lifecycle_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("game_id", sa.String(length=36), nullable=False),
        sa.Column("participant_id", sa.String(length=36), nullable=True),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column(
            "from_status",
            sa.Enum(
                "CONFIRMED",
                "IN_PROGRESS",
                "COMPLETED",
                "CANCELLED",
                "CLOSED",
                "ENDED_EARLY",
                name="game_event_from_status_enum",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column(
            "to_status",
            sa.Enum(
                "CONFIRMED",
                "IN_PROGRESS",
                "COMPLETED",
                "CANCELLED",
                "CLOSED",
                "ENDED_EARLY",
                name="game_event_to_status_enum",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("occurred_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name="fk_game_lifecycle_events_game_id_games",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["participant_id"],
            ["game_participants.id"],
            name="fk_game_lifecycle_events_participant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_game_lifecycle_events_actor_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_game_lifecycle_events_game_time",
        "game_lifecycle_events",
        ["game_id", "occurred_at"],
        unique=False,
    )
    op.create_index(
        "ix_game_lifecycle_events_participant_time",
        "game_lifecycle_events",
        ["participant_id", "occurred_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_game_lifecycle_events_participant_time", table_name="game_lifecycle_events"
    )
    op.drop_index(
        "ix_game_lifecycle_events_game_time", table_name="game_lifecycle_events"
    )
    op.drop_table("game_lifecycle_events")
    op.drop_index(
        "ix_game_participants_user_status", table_name="game_participants"
    )
    op.drop_index(
        "ix_game_participants_game_status", table_name="game_participants"
    )
    op.drop_table("game_participants")
    op.drop_index("ix_games_creator_status", table_name="games")
    op.drop_index("ix_games_status_scheduled_start", table_name="games")
    op.drop_table("games")
