"""Administrator audit/settings foundation; prepared only, never seed history.

Applying this migration requires separate owner approval.
"""
from alembic import context, op
from alembic.util import CommandError
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = 'f80801000001'
down_revision = 'e70701000001'
branch_labels = None
depends_on = None
TABLES = ('university_settings', 'administrative_audit_events')
OPTIONS = dict(mysql_engine='InnoDB', mysql_charset='utf8mb4', mysql_collate='utf8mb4_unicode_ci')


def upgrade():
    op.create_table('university_settings',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('campus_name', sa.String(80), nullable=False),
        sa.Column('announcement', sa.String(240), nullable=False),
        sa.Column('registration_enabled', sa.Boolean(), nullable=False),
        sa.Column('lobby_creation_enabled', sa.Boolean(), nullable=False),
        sa.Column('updated_by_user_id', sa.String(36), sa.ForeignKey('users.id', name='fk_university_settings_actor', ondelete='RESTRICT'), nullable=False),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint('id = 1', name='ck_university_settings_singleton'),
        sa.CheckConstraint('version >= 1', name='ck_university_settings_version'),
        sa.CheckConstraint('LENGTH(TRIM(campus_name)) > 0', name='ck_university_settings_name'), **OPTIONS)
    op.create_table('administrative_audit_events',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('actor_user_id', sa.String(36), sa.ForeignKey('users.id', name='fk_admin_audit_actor', ondelete='RESTRICT'), nullable=False),
        sa.Column('target_user_id', sa.String(36), sa.ForeignKey('users.id', name='fk_admin_audit_target', ondelete='RESTRICT'), nullable=True),
        sa.Column('settings_id', sa.Integer(), sa.ForeignKey('university_settings.id', name='fk_admin_audit_settings', ondelete='RESTRICT'), nullable=True),
        sa.Column('action', sa.String(32), nullable=False),
        sa.Column('reason', sa.String(1000), nullable=False),
        sa.Column('before_state', sa.JSON(), nullable=False),
        sa.Column('after_state', sa.JSON(), nullable=False),
        sa.Column('request_id', sa.String(36), nullable=False),
        sa.Column('payload_hash', sa.String(64), nullable=False),
        sa.Column('occurred_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.UniqueConstraint('actor_user_id', 'request_id', name='uq_admin_audit_request'),
        sa.CheckConstraint("action IN ('USER_ACCESS_CHANGED','SETTINGS_INITIALIZED','SETTINGS_CHANGED')", name='ck_admin_audit_action'),
        sa.CheckConstraint("(action = 'USER_ACCESS_CHANGED' AND target_user_id IS NOT NULL AND settings_id IS NULL) OR (action IN ('SETTINGS_INITIALIZED','SETTINGS_CHANGED') AND target_user_id IS NULL AND settings_id IS NOT NULL AND settings_id = 1)", name='ck_admin_audit_target'),
        sa.CheckConstraint('LENGTH(TRIM(reason)) > 0', name='ck_admin_audit_reason'), **OPTIONS)
    op.create_index('ix_admin_audit_time', 'administrative_audit_events', ['occurred_at', 'id'])
    op.create_index('ix_admin_audit_target_time', 'administrative_audit_events', ['target_user_id', 'occurred_at', 'id'])


def downgrade():
    if context.is_offline_mode():
        raise CommandError('Offline downgrade cannot verify audit preservation.')
    if context.get_x_argument(as_dictionary=True).get('allow_empty_admin_downgrade') != 'true':
        raise CommandError('Separate approval and allow_empty_admin_downgrade=true are required.')
    for name in TABLES:
        if op.get_bind().scalar(sa.text('SELECT COUNT(*) FROM ' + name)):
            raise CommandError('Administrator data exists; disable mutations and retain history.')
    for name in reversed(TABLES):
        op.drop_table(name)
