"""Restriction cycles, waiver decisions and audit; no inferred legacy backfill."""
from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision="cf0501000001"
down_revision="be4e01000001"
branch_labels=None
depends_on=None


def upgrade():
    opts=dict(mysql_engine="InnoDB",mysql_charset="utf8mb4",mysql_collate="utf8mb4_unicode_ci")
    op.create_table("restriction_states",
        sa.Column("user_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("points",sa.Integer(),nullable=False),
        sa.Column("restricted_until",mysql.DATETIME(fsp=6)),
        sa.Column("cycle_started_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("reviewed",sa.Boolean(),nullable=False),
        sa.CheckConstraint("points >= 0",name="ck_restriction_points_nonnegative"),**opts)
    op.create_table("penalty_waivers",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("penalty_id",sa.String(36),sa.ForeignKey("game_penalty_ledger.id",ondelete="RESTRICT"),unique=True,nullable=False),
        sa.Column("requested_by",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("reason",sa.String(1000),nullable=False),sa.Column("status",sa.String(16),nullable=False),
        sa.Column("requested_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("reviewed_by",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT")),
        sa.Column("reviewed_at",mysql.DATETIME(fsp=6)),sa.Column("decision_reason",sa.String(1000)),**opts)
    op.create_table("restriction_events",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("user_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("kind",sa.String(32),nullable=False),sa.Column("occurred_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("detail",sa.String(1000),nullable=False),**opts)
    op.create_index("ix_restriction_events_user_id","restriction_events",["user_id"])


def downgrade():
    if op.get_context().as_sql: raise CommandError("Offline downgrade refused.")
    for table in ("restriction_states","penalty_waivers","restriction_events"):
        if op.get_bind().scalar(sa.text(f"SELECT EXISTS(SELECT 1 FROM {table})")):
            raise CommandError("Restriction history exists; use a forward fix.")
    op.drop_table("penalty_waivers");op.drop_table("restriction_events");op.drop_table("restriction_states")
