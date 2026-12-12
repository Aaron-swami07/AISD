"""add cancellation penalty ledger and game minimum snapshot

Revision ID: b91f65d2c4a8
Revises: a7b314e2605d
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# revision identifiers, used by Alembic.
revision: str = "b91f65d2c4a8"
down_revision: Union[str, Sequence[str], None] = "a7b314e2605d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Detect invalid legacy targets before any DDL. Never rewrite a target to
    # make old data fit the new minimum-player invariant.
    if not op.get_context().as_sql:
        connection = op.get_bind()
        violation_count = connection.execute(
            sa.text(
                """
                SELECT COUNT(*)
                FROM games AS game_row
                JOIN game_formats AS format_row
                    ON format_row.id = game_row.game_format_id
                WHERE game_row.target_player_count < format_row.min_players
                """
            )
        ).scalar_one()
        if violation_count:
            examples = connection.execute(
                sa.text(
                    """
                    SELECT game_row.id, game_row.target_player_count, format_row.min_players
                    FROM games AS game_row
                    JOIN game_formats AS format_row
                        ON format_row.id = game_row.game_format_id
                    WHERE game_row.target_player_count < format_row.min_players
                    ORDER BY game_row.id
                    LIMIT 10
                    """
                )
            ).all()
            example_text = "; ".join(
                f"game={row.id}, target={row.target_player_count}, minimum={row.min_players}"
                for row in examples
            )
            raise CommandError(
                f"Cannot add the game minimum snapshot: {violation_count} legacy game(s) "
                "have target_player_count below their GameFormat.min_players. "
                f"No targets were changed. Examples: {example_text}"
            )

    # Backfill existing games from their current format before requiring the
    # immutable snapshot. Keep the operation safe for databases with history.
    op.add_column(
        "games",
        sa.Column("minimum_player_count", sa.Integer(), nullable=True),
    )
    op.execute(
        """
        UPDATE games AS game_row
        JOIN game_formats AS format_row
            ON format_row.id = game_row.game_format_id
        SET game_row.minimum_player_count = format_row.min_players
        """
    )
    op.alter_column(
        "games",
        "minimum_player_count",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.create_check_constraint(
        "ck_games_minimum_player_positive",
        "games",
        "minimum_player_count > 0",
    )
    op.create_check_constraint(
        "ck_games_minimum_player_lte_target",
        "games",
        "minimum_player_count <= target_player_count",
    )

    op.create_table(
        "game_penalty_ledger",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("game_id", sa.String(length=36), nullable=False),
        sa.Column("source_event_id", sa.String(length=36), nullable=False),
        sa.Column("points_delta", sa.Integer(), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_game_penalty_user_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name="fk_game_penalty_game_games",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_event_id"],
            ["game_lifecycle_events.id"],
            name="fk_game_penalty_source_event",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_event_id", name="uq_game_penalty_source_event"
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_game_penalty_user_created_at",
        "game_penalty_ledger",
        ["user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    # Check both data sources before any destructive DDL. The downgrade would
    # otherwise delete penalty history and game minimum snapshots.
    if op.get_context().as_sql:
        raise CommandError(
            "Cannot generate an offline downgrade for b91f65d2c4a8 because table emptiness "
            "cannot be verified. Run the guarded online downgrade only after both games and "
            "game_penalty_ledger are empty."
        )

    connection = op.get_bind()
    has_games = bool(
        connection.execute(sa.text("SELECT EXISTS(SELECT 1 FROM games)")).scalar_one()
    )
    has_penalty_entries = bool(
        connection.execute(
            sa.text("SELECT EXISTS(SELECT 1 FROM game_penalty_ledger)")
        ).scalar_one()
    )
    if has_games or has_penalty_entries:
        raise CommandError(
            "Cannot downgrade b91f65d2c4a8 while games or penalty ledger entries "
            "exist; the downgrade would delete game snapshots and/or penalty history. "
            "Preserve the records and empty both tables before retrying."
        )

    op.drop_index(
        "ix_game_penalty_user_created_at", table_name="game_penalty_ledger"
    )
    op.drop_table("game_penalty_ledger")
    op.drop_constraint(
        "ck_games_minimum_player_lte_target", "games", type_="check"
    )
    op.drop_constraint(
        "ck_games_minimum_player_positive", "games", type_="check"
    )
    op.drop_column("games", "minimum_player_count")
