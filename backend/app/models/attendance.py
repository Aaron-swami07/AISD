"""Additive attendance/case facts. Existing participation status is unchanged."""
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import UTCDateTime

OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


class AttendanceFact:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id", ondelete="RESTRICT"))
    actor_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    request_id: Mapped[str] = mapped_column(String(36))
    payload_hash: Mapped[str] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))
    lifecycle_event_id: Mapped[str] = mapped_column(ForeignKey("game_lifecycle_events.id", ondelete="RESTRICT"), unique=True)


class AttendanceCheckin(AttendanceFact, Base):
    __tablename__ = "attendance_checkins"
    __table_args__ = (
        ForeignKeyConstraint(["game_id", "participant_id"], ["game_participants.game_id", "game_participants.id"], ondelete="RESTRICT", name="fk_attendance_participant"),
        UniqueConstraint("game_id", "participant_id", name="uq_attendance_participant"),
        UniqueConstraint("actor_user_id", "request_id", name="uq_attendance_request"), OPTIONS,
    )
    participant_id: Mapped[str] = mapped_column(String(36))


class NoShowReport(AttendanceFact, Base):
    __tablename__ = "no_show_reports"
    __table_args__ = (
        ForeignKeyConstraint(["game_id", "participant_id"], ["game_participants.game_id", "game_participants.id"], ondelete="RESTRICT", name="fk_no_show_target"),
        UniqueConstraint("game_id", "participant_id", name="uq_no_show_target"),
        UniqueConstraint("id", "game_id", name="uq_no_show_report_scope"),
        UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_report_request"),
        CheckConstraint("dispute_deadline > occurred_at", name="ck_no_show_deadline"),
        Index("ix_no_show_deadline", "dispute_deadline", "id"),
        Index("ix_no_show_reporter_time", "actor_user_id", "occurred_at", "id"), OPTIONS,
    )
    participant_id: Mapped[str] = mapped_column(String(36))
    statement: Mapped[str] = mapped_column(String(2000))
    evidence: Mapped[str] = mapped_column(String(4000), default="")
    dispute_deadline: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))


class NoShowStatement(AttendanceFact, Base):
    __tablename__ = "no_show_statements"
    __table_args__ = (
        ForeignKeyConstraint(["report_id", "game_id"], ["no_show_reports.id", "no_show_reports.game_id"], ondelete="RESTRICT", name="fk_no_show_statement_report"),
        ForeignKeyConstraint(["game_id", "participant_id"], ["game_participants.game_id", "game_participants.id"], ondelete="RESTRICT", name="fk_no_show_witness"),
        UniqueConstraint("report_id", "participant_id", name="uq_no_show_witness"),
        UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_statement_request"), OPTIONS,
    )
    report_id: Mapped[str] = mapped_column(String(36))
    participant_id: Mapped[str] = mapped_column(String(36))
    statement: Mapped[str] = mapped_column(String(2000))
    evidence: Mapped[str] = mapped_column(String(4000), default="")


class NoShowResponse(AttendanceFact, Base):
    __tablename__ = "no_show_responses"
    __table_args__ = (
        ForeignKeyConstraint(["report_id", "game_id"], ["no_show_reports.id", "no_show_reports.game_id"], ondelete="RESTRICT", name="fk_no_show_response_report"),
        UniqueConstraint("report_id", name="uq_no_show_response"),
        UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_response_request"), OPTIONS,
    )
    report_id: Mapped[str] = mapped_column(String(36))
    statement: Mapped[str] = mapped_column(String(2000))
    evidence: Mapped[str] = mapped_column(String(4000), default="")


class NoShowDecision(AttendanceFact, Base):
    __tablename__ = "no_show_decisions"
    __table_args__ = (
        ForeignKeyConstraint(["report_id", "game_id"], ["no_show_reports.id", "no_show_reports.game_id"], ondelete="RESTRICT", name="fk_no_show_decision_report"),
        UniqueConstraint("report_id", name="uq_no_show_decision"),
        UniqueConstraint("actor_user_id", "request_id", name="uq_no_show_decision_request"),
        CheckConstraint("outcome IN ('CONFIRMED','OVERTURNED')", name="ck_no_show_outcome"), OPTIONS,
    )
    report_id: Mapped[str] = mapped_column(String(36))
    outcome: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(2000))


def preserve_fact(*args):
    raise ValueError("Attendance and case facts are immutable; preserve the submitted history.")


for model in (AttendanceCheckin, NoShowReport, NoShowStatement, NoShowResponse, NoShowDecision):
    event.listen(model, "before_update", preserve_fact)
    event.listen(model, "before_delete", preserve_fact)
