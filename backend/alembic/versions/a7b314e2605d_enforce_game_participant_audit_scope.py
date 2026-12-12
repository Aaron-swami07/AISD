"""enforce game scope for participant audit events

Revision ID: a7b314e2605d
Revises: e64fd6f1ab21
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a7b314e2605d"
down_revision: Union[str, Sequence[str], None] = "e64fd6f1ab21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # MySQL DDL is not generally rolled back as one transaction. Detect legacy
    # mismatches before changing constraints so a failed upgrade is clean.
    if not op.get_context().as_sql:
        mismatch = op.get_bind().execute(
            sa.text(
                """
                SELECT audit_row.id
                FROM game_lifecycle_events AS audit_row
                LEFT JOIN game_participants AS participant_row
                    ON participant_row.id = audit_row.participant_id
                WHERE audit_row.participant_id IS NOT NULL
                  AND (
                      participant_row.id IS NULL
                      OR participant_row.game_id <> audit_row.game_id
                  )
                LIMIT 1
                """
            )
        ).first()
        if mismatch is not None:
            raise RuntimeError(
                "Cannot enforce participant/game audit scope while mismatched "
                "game_lifecycle_events rows exist. Resolve them before upgrading."
            )

    # MySQL requires the referenced column tuple to have a unique key.
    op.create_unique_constraint(
        "uq_game_participants_game_id_id",
        "game_participants",
        ["game_id", "id"],
    )
    op.create_index(
        "ix_game_lifecycle_events_game_participant",
        "game_lifecycle_events",
        ["game_id", "participant_id"],
        unique=False,
    )
    # Add the stronger key before dropping the old one. If creation fails, the
    # existing participant FK continues protecting rows through the retry.
    op.create_foreign_key(
        "fk_game_lifecycle_events_game_participant",
        "game_lifecycle_events",
        "game_participants",
        ["game_id", "participant_id"],
        ["game_id", "id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint(
        "fk_game_lifecycle_events_participant_id",
        "game_lifecycle_events",
        type_="foreignkey",
    )


def downgrade() -> None:
    # Restore the weaker FK before removing the composite constraint so audit
    # references remain protected throughout the downgrade.
    op.create_foreign_key(
        "fk_game_lifecycle_events_participant_id",
        "game_lifecycle_events",
        "game_participants",
        ["participant_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint(
        "fk_game_lifecycle_events_game_participant",
        "game_lifecycle_events",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_game_lifecycle_events_game_participant",
        table_name="game_lifecycle_events",
    )
    op.drop_constraint(
        "uq_game_participants_game_id_id",
        "game_participants",
        type_="unique",
    )
