"""Ownership foundation. Prepared only; live schema review and approval required."""
from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision="be4e01000001"
down_revision="ab4d01000001"
branch_labels=None
depends_on=None


def upgrade():
    op.add_column("games",sa.Column("current_owner_id",sa.String(36),nullable=True))
    op.create_foreign_key("fk_games_current_owner","games","users",["current_owner_id"],["id"],ondelete="RESTRICT")
    op.create_index("ix_games_current_owner_id","games",["current_owner_id"])
    # Existing rows retain NULL: application interprets that as creator ownership.
    options=dict(mysql_engine="InnoDB",mysql_charset="utf8mb4",mysql_collate="utf8mb4_unicode_ci")
    op.create_table("ownership_offers",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("game_id",sa.String(36),sa.ForeignKey("games.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("active_game_id",sa.String(36),sa.ForeignKey("games.id",ondelete="RESTRICT"),nullable=True),
        sa.Column("previous_owner_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("initiated_by",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("claimed_by",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=True),
        sa.Column("opened_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("expires_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("resolved_at",mysql.DATETIME(fsp=6),nullable=True),
        sa.Column("status",sa.String(16),nullable=False),sa.Column("reason",sa.String(1000),nullable=False),
        sa.UniqueConstraint("active_game_id",name="uq_ownership_active_game"),**options)
    op.create_index("ix_ownership_offers_game_id","ownership_offers",["game_id"])
    op.create_table("ownership_notices",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("offer_id",sa.String(36),sa.ForeignKey("ownership_offers.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("user_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("kind",sa.String(24),nullable=False),
        sa.Column("created_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.UniqueConstraint("offer_id","user_id","kind",name="uq_ownership_notice"),**options)


def downgrade():
    if op.get_context().as_sql: raise CommandError("Offline downgrade refused.")
    for query in ("SELECT 1 FROM ownership_offers","SELECT 1 FROM ownership_notices","SELECT 1 FROM games WHERE current_owner_id IS NOT NULL"):
        if op.get_bind().scalar(sa.text("SELECT EXISTS("+query+")")):
            raise CommandError("Ownership history exists; use a forward fix.")
    op.drop_table("ownership_notices");op.drop_table("ownership_offers")
    op.drop_index("ix_games_current_owner_id",table_name="games")
    op.drop_constraint("fk_games_current_owner","games",type_="foreignkey")
    op.drop_column("games","current_owner_id")
