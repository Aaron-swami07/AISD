"""Attendance and private no-show case facts; additive, no historical backfill.

Prepared only. Applying to any database requires separate owner approval.
"""
from alembic import context, op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "e70701000001"
down_revision = "d60601000001"
branch_labels = None
depends_on = None
TABLES = ("attendance_checkins", "no_show_reports", "no_show_statements", "no_show_responses", "no_show_decisions")
OPTIONS = dict(mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")


def common():
    return [sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("game_id", sa.String(36), sa.ForeignKey("games.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("actor_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("request_id", sa.String(36), nullable=False),
            sa.Column("payload_hash", sa.String(64), nullable=False),
            sa.Column("occurred_at", mysql.DATETIME(fsp=6), nullable=False),
            sa.Column("lifecycle_event_id", sa.String(36), sa.ForeignKey("game_lifecycle_events.id", ondelete="RESTRICT"), nullable=False, unique=True)]


def evidence():
    return [sa.Column("statement", sa.String(2000), nullable=False), sa.Column("evidence", sa.String(4000), nullable=False)]


def participant(name):
    return sa.ForeignKeyConstraint(["game_id", "participant_id"], ["game_participants.game_id", "game_participants.id"], name=name, ondelete="RESTRICT")


def case(name):
    return sa.ForeignKeyConstraint(["report_id", "game_id"], ["no_show_reports.id", "no_show_reports.game_id"], name=name, ondelete="RESTRICT")


def upgrade():
    op.create_table("attendance_checkins", *common(), sa.Column("participant_id", sa.String(36), nullable=False),
                    participant("fk_attendance_participant"), sa.UniqueConstraint("game_id", "participant_id", name="uq_attendance_participant"),
                    sa.UniqueConstraint("actor_user_id", "request_id", name="uq_attendance_request"), **OPTIONS)
    op.create_table("no_show_reports", *common(), sa.Column("participant_id", sa.String(36), nullable=False), *evidence(),
                    sa.Column("dispute_deadline", mysql.DATETIME(fsp=6), nullable=False), participant("fk_no_show_target"),
                    sa.UniqueConstraint("game_id", "participant_id", name="uq_no_show_target"),
                    sa.UniqueConstraint("id", "game_id", name="uq_no_show_report_scope"),
                    sa.UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_report_request"),
                    sa.CheckConstraint("dispute_deadline > occurred_at", name="ck_no_show_deadline"), **OPTIONS)
    op.create_index("ix_no_show_deadline", "no_show_reports", ["dispute_deadline", "id"])
    op.create_index("ix_no_show_reporter_time", "no_show_reports", ["actor_user_id", "occurred_at", "id"])
    op.create_table("no_show_statements", *common(), sa.Column("report_id", sa.String(36), nullable=False),
                    sa.Column("participant_id", sa.String(36), nullable=False), *evidence(),
                    case("fk_no_show_statement_report"), participant("fk_no_show_witness"),
                    sa.UniqueConstraint("report_id", "participant_id", name="uq_no_show_witness"),
                    sa.UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_statement_request"), **OPTIONS)
    op.create_table("no_show_responses", *common(), sa.Column("report_id", sa.String(36), nullable=False), *evidence(),
                    case("fk_no_show_response_report"), sa.UniqueConstraint("report_id", name="uq_no_show_response"),
                    sa.UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_response_request"), **OPTIONS)
    op.create_table("no_show_decisions", *common(), sa.Column("report_id", sa.String(36), nullable=False),
                    sa.Column("outcome", sa.String(16), nullable=False), sa.Column("reason", sa.String(2000), nullable=False),
                    case("fk_no_show_decision_report"), sa.UniqueConstraint("report_id", name="uq_no_show_decision"),
                    sa.UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_decision_request"),
                    sa.CheckConstraint("outcome IN ('CONFIRMED','OVERTURNED')", name="ck_no_show_outcome"), **OPTIONS)


def downgrade():
    if context.is_offline_mode():
        raise CommandError("Offline downgrade cannot verify preservation of attendance history.")
    if context.get_x_argument(as_dictionary=True).get("allow_empty_attendance_downgrade") != "true":
        raise CommandError("Explicit approval and allow_empty_attendance_downgrade=true are required.")
    bind = op.get_bind()
    for name in TABLES:
        if bind.scalar(sa.text("SELECT COUNT(*) FROM " + name)):
            raise CommandError("Attendance/case history exists. Disable the feature; do not drop its records.")
    for name in reversed(TABLES):
        op.drop_table(name)
