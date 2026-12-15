-- REVIEW ONLY. Generated without database connections. Not applied.
-- Owner approval, private backup and recovery rehearsal required before execution.
-- Existing records must be preserved; do not execute this preview directly.

-- Running upgrade cf0501000001 -> d60601000001

ALTER TABLE games ADD COLUMN readiness_checked_at DATETIME(6);

ALTER TABLE games ADD COLUMN readiness_player_count INTEGER;

ALTER TABLE games ADD CONSTRAINT ck_games_readiness_pair CHECK ((readiness_checked_at IS NULL AND readiness_player_count IS NULL) OR (readiness_checked_at IS NOT NULL AND readiness_player_count IS NOT NULL AND readiness_player_count >= 0));

CREATE INDEX ix_games_lifecycle_due ON games (status, readiness_checked_at, scheduled_start_at);

CREATE TABLE notifications (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    game_id VARCHAR(36), 
    source_key VARCHAR(64) NOT NULL, 
    kind VARCHAR(64) NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    body TEXT NOT NULL, 
    created_at DATETIME(6) NOT NULL, 
    read_at DATETIME(6), 
    PRIMARY KEY (id), 
    CONSTRAINT uq_notification_source_user UNIQUE (source_key, user_id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    FOREIGN KEY(game_id) REFERENCES games (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE INDEX ix_notification_user_time ON notifications (user_id, created_at, id);

CREATE TABLE notification_deliveries (
    id VARCHAR(36) NOT NULL, 
    notification_id VARCHAR(36) NOT NULL, 
    channel VARCHAR(16) NOT NULL, 
    status VARCHAR(16) NOT NULL, 
    attempt_count INTEGER NOT NULL, 
    next_attempt_at DATETIME(6) NOT NULL, 
    lease_token VARCHAR(36), 
    lease_until DATETIME(6), 
    sent_at DATETIME(6), 
    failure_category VARCHAR(64), 
    PRIMARY KEY (id), 
    CONSTRAINT uq_delivery_notification_channel UNIQUE (notification_id, channel), 
    CONSTRAINT ck_delivery_channel CHECK (channel = 'EMAIL'), 
    CONSTRAINT ck_delivery_status CHECK (status IN ('PENDING','IN_FLIGHT','SENT','DEAD')), 
    CONSTRAINT ck_delivery_attempts CHECK (attempt_count >= 0 AND attempt_count <= 8), 
    CONSTRAINT ck_delivery_lease CHECK ((status = 'IN_FLIGHT' AND lease_token IS NOT NULL AND lease_until IS NOT NULL) OR (status <> 'IN_FLIGHT' AND lease_token IS NULL AND lease_until IS NULL)), 
    FOREIGN KEY(notification_id) REFERENCES notifications (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE INDEX ix_delivery_due ON notification_deliveries (status, next_attempt_at, id);

UPDATE alembic_version SET version_num='d60601000001' WHERE alembic_version.version_num = 'cf0501000001';

-- Running upgrade d60601000001 -> e70701000001

CREATE TABLE attendance_checkins (
    id VARCHAR(36) NOT NULL, 
    game_id VARCHAR(36) NOT NULL, 
    actor_user_id VARCHAR(36) NOT NULL, 
    request_id VARCHAR(36) NOT NULL, 
    payload_hash VARCHAR(64) NOT NULL, 
    occurred_at DATETIME(6) NOT NULL, 
    lifecycle_event_id VARCHAR(36) NOT NULL, 
    participant_id VARCHAR(36) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_attendance_participant FOREIGN KEY(game_id, participant_id) REFERENCES game_participants (game_id, id) ON DELETE RESTRICT, 
    CONSTRAINT uq_attendance_participant UNIQUE (game_id, participant_id), 
    CONSTRAINT uq_attendance_request UNIQUE (actor_user_id, request_id), 
    FOREIGN KEY(game_id) REFERENCES games (id) ON DELETE RESTRICT, 
    FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    UNIQUE (lifecycle_event_id), 
    FOREIGN KEY(lifecycle_event_id) REFERENCES game_lifecycle_events (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE no_show_reports (
    id VARCHAR(36) NOT NULL, 
    game_id VARCHAR(36) NOT NULL, 
    actor_user_id VARCHAR(36) NOT NULL, 
    request_id VARCHAR(36) NOT NULL, 
    payload_hash VARCHAR(64) NOT NULL, 
    occurred_at DATETIME(6) NOT NULL, 
    lifecycle_event_id VARCHAR(36) NOT NULL, 
    participant_id VARCHAR(36) NOT NULL, 
    statement VARCHAR(2000) NOT NULL, 
    evidence VARCHAR(4000) NOT NULL, 
    dispute_deadline DATETIME(6) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_no_show_target FOREIGN KEY(game_id, participant_id) REFERENCES game_participants (game_id, id) ON DELETE RESTRICT, 
    CONSTRAINT uq_no_show_target UNIQUE (game_id, participant_id), 
    CONSTRAINT uq_no_show_report_scope UNIQUE (id, game_id), 
    CONSTRAINT uq_no_show_report_request UNIQUE (actor_user_id, request_id), 
    CONSTRAINT ck_no_show_deadline CHECK (dispute_deadline > occurred_at), 
    FOREIGN KEY(game_id) REFERENCES games (id) ON DELETE RESTRICT, 
    FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    UNIQUE (lifecycle_event_id), 
    FOREIGN KEY(lifecycle_event_id) REFERENCES game_lifecycle_events (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE INDEX ix_no_show_deadline ON no_show_reports (dispute_deadline, id);

CREATE INDEX ix_no_show_reporter_time ON no_show_reports (actor_user_id, occurred_at, id);

CREATE TABLE no_show_statements (
    id VARCHAR(36) NOT NULL, 
    game_id VARCHAR(36) NOT NULL, 
    actor_user_id VARCHAR(36) NOT NULL, 
    request_id VARCHAR(36) NOT NULL, 
    payload_hash VARCHAR(64) NOT NULL, 
    occurred_at DATETIME(6) NOT NULL, 
    lifecycle_event_id VARCHAR(36) NOT NULL, 
    report_id VARCHAR(36) NOT NULL, 
    participant_id VARCHAR(36) NOT NULL, 
    statement VARCHAR(2000) NOT NULL, 
    evidence VARCHAR(4000) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_no_show_statement_report FOREIGN KEY(report_id, game_id) REFERENCES no_show_reports (id, game_id) ON DELETE RESTRICT, 
    CONSTRAINT fk_no_show_witness FOREIGN KEY(game_id, participant_id) REFERENCES game_participants (game_id, id) ON DELETE RESTRICT, 
    CONSTRAINT uq_no_show_witness UNIQUE (report_id, participant_id), 
    CONSTRAINT uq_no_show_statement_request UNIQUE (actor_user_id, request_id), 
    FOREIGN KEY(game_id) REFERENCES games (id) ON DELETE RESTRICT, 
    FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    UNIQUE (lifecycle_event_id), 
    FOREIGN KEY(lifecycle_event_id) REFERENCES game_lifecycle_events (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE no_show_responses (
    id VARCHAR(36) NOT NULL, 
    game_id VARCHAR(36) NOT NULL, 
    actor_user_id VARCHAR(36) NOT NULL, 
    request_id VARCHAR(36) NOT NULL, 
    payload_hash VARCHAR(64) NOT NULL, 
    occurred_at DATETIME(6) NOT NULL, 
    lifecycle_event_id VARCHAR(36) NOT NULL, 
    report_id VARCHAR(36) NOT NULL, 
    statement VARCHAR(2000) NOT NULL, 
    evidence VARCHAR(4000) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_no_show_response_report FOREIGN KEY(report_id, game_id) REFERENCES no_show_reports (id, game_id) ON DELETE RESTRICT, 
    CONSTRAINT uq_no_show_response UNIQUE (report_id), 
    CONSTRAINT uq_no_show_response_request UNIQUE (actor_user_id, request_id), 
    FOREIGN KEY(game_id) REFERENCES games (id) ON DELETE RESTRICT, 
    FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    UNIQUE (lifecycle_event_id), 
    FOREIGN KEY(lifecycle_event_id) REFERENCES game_lifecycle_events (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE no_show_decisions (
    id VARCHAR(36) NOT NULL, 
    game_id VARCHAR(36) NOT NULL, 
    actor_user_id VARCHAR(36) NOT NULL, 
    request_id VARCHAR(36) NOT NULL, 
    payload_hash VARCHAR(64) NOT NULL, 
    occurred_at DATETIME(6) NOT NULL, 
    lifecycle_event_id VARCHAR(36) NOT NULL, 
    report_id VARCHAR(36) NOT NULL, 
    outcome VARCHAR(16) NOT NULL, 
    reason VARCHAR(2000) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_no_show_decision_report FOREIGN KEY(report_id, game_id) REFERENCES no_show_reports (id, game_id) ON DELETE RESTRICT, 
    CONSTRAINT uq_no_show_decision UNIQUE (report_id), 
    CONSTRAINT uq_no_show_decision_request UNIQUE (actor_user_id, request_id), 
    CONSTRAINT ck_no_show_outcome CHECK (outcome IN ('CONFIRMED','OVERTURNED')), 
    FOREIGN KEY(game_id) REFERENCES games (id) ON DELETE RESTRICT, 
    FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    UNIQUE (lifecycle_event_id), 
    FOREIGN KEY(lifecycle_event_id) REFERENCES game_lifecycle_events (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

UPDATE alembic_version SET version_num='e70701000001' WHERE alembic_version.version_num = 'd60601000001';

-- Running upgrade e70701000001 -> f80801000001

CREATE TABLE university_settings (
    id INTEGER NOT NULL, 
    version INTEGER NOT NULL, 
    campus_name VARCHAR(80) NOT NULL, 
    announcement VARCHAR(240) NOT NULL, 
    registration_enabled BOOL NOT NULL, 
    lobby_creation_enabled BOOL NOT NULL, 
    updated_by_user_id VARCHAR(36) NOT NULL, 
    updated_at DATETIME(6) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_university_settings_singleton CHECK (id = 1), 
    CONSTRAINT ck_university_settings_version CHECK (version >= 1), 
    CONSTRAINT ck_university_settings_name CHECK (LENGTH(TRIM(campus_name)) > 0), 
    CONSTRAINT fk_university_settings_actor FOREIGN KEY(updated_by_user_id) REFERENCES users (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE administrative_audit_events (
    id VARCHAR(36) NOT NULL, 
    actor_user_id VARCHAR(36) NOT NULL, 
    target_user_id VARCHAR(36), 
    settings_id INTEGER, 
    action VARCHAR(32) NOT NULL, 
    reason VARCHAR(1000) NOT NULL, 
    before_state JSON NOT NULL, 
    after_state JSON NOT NULL, 
    request_id VARCHAR(36) NOT NULL, 
    payload_hash VARCHAR(64) NOT NULL, 
    occurred_at DATETIME(6) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_admin_audit_request UNIQUE (actor_user_id, request_id), 
    CONSTRAINT ck_admin_audit_action CHECK (action IN ('USER_ACCESS_CHANGED','SETTINGS_INITIALIZED','SETTINGS_CHANGED')), 
    CONSTRAINT ck_admin_audit_target CHECK ((action = 'USER_ACCESS_CHANGED' AND target_user_id IS NOT NULL AND settings_id IS NULL) OR (action IN ('SETTINGS_INITIALIZED','SETTINGS_CHANGED') AND target_user_id IS NULL AND settings_id IS NOT NULL AND settings_id = 1)), 
    CONSTRAINT ck_admin_audit_reason CHECK (LENGTH(TRIM(reason)) > 0), 
    CONSTRAINT fk_admin_audit_actor FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_admin_audit_target FOREIGN KEY(target_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_admin_audit_settings FOREIGN KEY(settings_id) REFERENCES university_settings (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE INDEX ix_admin_audit_time ON administrative_audit_events (occurred_at, id);

CREATE INDEX ix_admin_audit_target_time ON administrative_audit_events (target_user_id, occurred_at, id);

UPDATE alembic_version SET version_num='f80801000001' WHERE alembic_version.version_num = 'e70701000001';

