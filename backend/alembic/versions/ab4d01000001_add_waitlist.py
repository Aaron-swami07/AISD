"""Waitlist foundation. Prepared only; deployment requires live schema review."""
from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision="ab4d01000001"
down_revision="f26c4a01b903"
branch_labels=None
depends_on=None


def upgrade():
    options=dict(mysql_engine="InnoDB",mysql_charset="utf8mb4",mysql_collate="utf8mb4_unicode_ci")
    op.create_table("waitlist_offers",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("game_id",sa.String(36),sa.ForeignKey("games.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("opened_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("expires_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("status",sa.String(16),nullable=False),**options)
    op.create_index("ix_waitlist_offers_game_id","waitlist_offers",["game_id"])
    op.create_table("waitlist_entries",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("game_id",sa.String(36),sa.ForeignKey("games.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("user_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("status",sa.String(16),nullable=False),
        sa.Column("joined_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("offer_id",sa.String(36),sa.ForeignKey("waitlist_offers.id",ondelete="RESTRICT")),
        sa.UniqueConstraint("game_id","user_id",name="uq_waitlist_game_user"),**options)
    op.create_index("ix_waitlist_user_status","waitlist_entries",["user_id","status"])
    op.create_table("waitlist_notices",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("offer_id",sa.String(36),sa.ForeignKey("waitlist_offers.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("user_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("kind",sa.String(24),nullable=False),
        sa.Column("created_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.UniqueConstraint("offer_id","user_id","kind",name="uq_waitlist_notice"),**options)


def downgrade():
    if op.get_context().as_sql: raise CommandError("Offline downgrade refused.")
    for table in ("waitlist_entries","waitlist_offers","waitlist_notices"):
        if op.get_bind().scalar(sa.text(f"SELECT EXISTS(SELECT 1 FROM {table})")):
            raise CommandError("Waitlist history exists; use a forward fix.")
    op.drop_table("waitlist_notices")
    op.drop_table("waitlist_entries")
    op.drop_table("waitlist_offers")
