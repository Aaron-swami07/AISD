"""create developer-configured sports catalog tables

Revision ID: c0a12f5e9d41
Revises: 83c8153e2923
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c0a12f5e9d41"
down_revision: Union[str, Sequence[str], None] = "83c8153e2923"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "INDOOR",
                "OUTDOOR",
                name="sport_category_enum",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("venue_description", sa.String(length=500), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_sports_name"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index("ix_sports_active_name", "sports", ["is_active", "name"], unique=False)

    op.create_table(
        "game_formats",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("sport_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("min_players", sa.Integer(), nullable=False),
        sa.Column("max_players", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("min_players > 0", name="ck_game_formats_min_players_positive"),
        sa.CheckConstraint(
            "max_players >= min_players", name="ck_game_formats_max_players_gte_min"
        ),
        sa.ForeignKeyConstraint(
            ["sport_id"],
            ["sports.id"],
            name="fk_game_formats_sport_id_sports",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sport_id", "name", name="uq_game_formats_sport_name"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_game_formats_sport_active_name",
        "game_formats",
        ["sport_id", "is_active", "name"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_game_formats_sport_active_name", table_name="game_formats")
    op.drop_table("game_formats")
    op.drop_index("ix_sports_active_name", table_name="sports")
    op.drop_table("sports")
