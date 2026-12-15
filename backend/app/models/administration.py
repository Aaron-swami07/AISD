"""Prepared administrator persistence; no service activation or default seeding."""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, JSON, String, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import UTCDateTime

OPTIONS = dict(mysql_engine='InnoDB', mysql_charset='utf8mb4', mysql_collate='utf8mb4_unicode_ci')


class UniversitySettings(Base):
    __tablename__ = 'university_settings'
    __table_args__ = (
        CheckConstraint('id = 1', name='ck_university_settings_singleton'),
        CheckConstraint('version >= 1', name='ck_university_settings_version'),
        CheckConstraint('LENGTH(TRIM(campus_name)) > 0', name='ck_university_settings_name'),
        OPTIONS,
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    campus_name: Mapped[str] = mapped_column(String(80), nullable=False)
    announcement: Mapped[str] = mapped_column(String(240), nullable=False)
    registration_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    lobby_creation_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    updated_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id', name='fk_university_settings_actor', ondelete='RESTRICT'), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False)
    # Future services must also lock this singleton before administrator mutations.
    __mapper_args__ = {'version_id_col': version, 'version_id_generator': False}


class AdministrativeAuditEvent(Base):
    __tablename__ = 'administrative_audit_events'
    __table_args__ = (
        UniqueConstraint('actor_user_id', 'request_id', name='uq_admin_audit_request'),
        CheckConstraint("action IN ('USER_ACCESS_CHANGED','SETTINGS_INITIALIZED','SETTINGS_CHANGED')", name='ck_admin_audit_action'),
        CheckConstraint("(action = 'USER_ACCESS_CHANGED' AND target_user_id IS NOT NULL AND settings_id IS NULL) OR (action IN ('SETTINGS_INITIALIZED','SETTINGS_CHANGED') AND target_user_id IS NULL AND settings_id IS NOT NULL AND settings_id = 1)", name='ck_admin_audit_target'),
        CheckConstraint('LENGTH(TRIM(reason)) > 0', name='ck_admin_audit_reason'),
        Index('ix_admin_audit_time', 'occurred_at', 'id'),
        Index('ix_admin_audit_target_time', 'target_user_id', 'occurred_at', 'id'),
        OPTIONS,
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id', name='fk_admin_audit_actor', ondelete='RESTRICT'), nullable=False)
    target_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey('users.id', name='fk_admin_audit_target', ondelete='RESTRICT'), nullable=True)
    settings_id: Mapped[int | None] = mapped_column(Integer, ForeignKey('university_settings.id', name='fk_admin_audit_settings', ondelete='RESTRICT'), nullable=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    before_state: Mapped[dict] = mapped_column(JSON, nullable=False)
    after_state: Mapped[dict] = mapped_column(JSON, nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False)


def preserve_admin_audit(*args):
    raise ValueError('Administrative audit history is immutable.')


event.listen(AdministrativeAuditEvent, 'before_update', preserve_admin_audit)
event.listen(AdministrativeAuditEvent, 'before_delete', preserve_admin_audit)
