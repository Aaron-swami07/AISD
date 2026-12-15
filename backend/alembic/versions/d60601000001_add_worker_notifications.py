"""Milestone 6 readiness and transactional notifications; no legacy backfill.

Prepared only. Stop writers and obtain explicit approval before application.
"""
from alembic import op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision="d60601000001"
down_revision="cf0501000001"
branch_labels=None
depends_on=None


def upgrade():
    op.add_column("games",sa.Column("readiness_checked_at",mysql.DATETIME(fsp=6),nullable=True))
    op.add_column("games",sa.Column("readiness_player_count",sa.Integer(),nullable=True))
    op.create_check_constraint("ck_games_readiness_pair","games",
        "(readiness_checked_at IS NULL AND readiness_player_count IS NULL) OR "
        "(readiness_checked_at IS NOT NULL AND readiness_player_count IS NOT NULL AND readiness_player_count >= 0)")
    op.create_index("ix_games_lifecycle_due","games",["status","readiness_checked_at","scheduled_start_at"])
    options=dict(mysql_engine="InnoDB",mysql_charset="utf8mb4",mysql_collate="utf8mb4_unicode_ci")
    op.create_table("notifications",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("user_id",sa.String(36),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("game_id",sa.String(36),sa.ForeignKey("games.id",ondelete="RESTRICT"),nullable=True),
        sa.Column("source_key",sa.String(64),nullable=False),sa.Column("kind",sa.String(64),nullable=False),
        sa.Column("title",sa.String(200),nullable=False),sa.Column("body",sa.Text(),nullable=False),
        sa.Column("created_at",mysql.DATETIME(fsp=6),nullable=False),sa.Column("read_at",mysql.DATETIME(fsp=6)),
        sa.UniqueConstraint("source_key","user_id",name="uq_notification_source_user"),**options)
    op.create_index("ix_notification_user_time","notifications",["user_id","created_at","id"])
    op.create_table("notification_deliveries",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("notification_id",sa.String(36),sa.ForeignKey("notifications.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("channel",sa.String(16),nullable=False),sa.Column("status",sa.String(16),nullable=False),
        sa.Column("attempt_count",sa.Integer(),nullable=False),
        sa.Column("next_attempt_at",mysql.DATETIME(fsp=6),nullable=False),
        sa.Column("lease_token",sa.String(36)),sa.Column("lease_until",mysql.DATETIME(fsp=6)),
        sa.Column("sent_at",mysql.DATETIME(fsp=6)),sa.Column("failure_category",sa.String(64)),
        sa.UniqueConstraint("notification_id","channel",name="uq_delivery_notification_channel"),
        sa.CheckConstraint("channel = 'EMAIL'",name="ck_delivery_channel"),
        sa.CheckConstraint("status IN ('PENDING','IN_FLIGHT','SENT','DEAD')",name="ck_delivery_status"),
        sa.CheckConstraint("attempt_count >= 0 AND attempt_count <= 8",name="ck_delivery_attempts"),
        sa.CheckConstraint("(status = 'IN_FLIGHT' AND lease_token IS NOT NULL AND lease_until IS NOT NULL) OR (status <> 'IN_FLIGHT' AND lease_token IS NULL AND lease_until IS NULL)",name="ck_delivery_lease"),**options)
    op.create_index("ix_delivery_due","notification_deliveries",["status","next_attempt_at","id"])


def downgrade():
    if op.get_context().as_sql: raise CommandError("Offline downgrade refused: inspect preserved history online.")
    conn=op.get_bind()
    for query in ("SELECT 1 FROM notifications","SELECT 1 FROM notification_deliveries",
                  "SELECT 1 FROM games WHERE readiness_checked_at IS NOT NULL OR readiness_player_count IS NOT NULL"):
        if conn.scalar(sa.text("SELECT EXISTS("+query+")")):
            raise CommandError("Milestone 6 history exists; preserve it with a forward fix.")
    op.drop_table("notification_deliveries");op.drop_table("notifications")
    op.drop_index("ix_games_lifecycle_due",table_name="games")
    op.drop_constraint("ck_games_readiness_pair","games",type_="check")
    op.drop_column("games","readiness_player_count");op.drop_column("games","readiness_checked_at")
