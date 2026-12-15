"""Prepared acceptance only. No migrations; separate fixture-write approval required.

Exercise real registration/creation and settings races on exclusive unisport_ai_test.
Only activation seams are replaced in this process. SMTP remains blocked.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import delete, event, func, select
from sqlalchemy.orm import Session

from tests.test_administration_mysql import admin_env
from tests.test_administration_unit import settings_command
from tests.mysql_fixture_cleanup import cleanup_user_children
from app.core.config import settings
from app.models.administration import UniversitySettings
from app.models.email_verification_token import EmailVerificationToken
from app.models.enums import SportCategory
from app.models.game import Game, GameLifecycleEvent, GameParticipant, GameParticipationEvent
from app.models.game_slot import CollegeTimeSlot, GameSlotReservation
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.schemas.game import GameCreateRequest
from app.services.administration import AdministrationService
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.services.game_service import GameService
from app.services.restrictions import RestrictionService
from app.services.university_policy import UniversityPolicyService, UniversityPolicyUnavailable

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def policy_write_approved():
    if os.getenv('UNIVERSITY_POLICY_MYSQL_WRITE_APPROVED') != '1':
        pytest.skip('Separate university-policy fixture-write approval required.')


@pytest.fixture
def policy_env(admin_env, monkeypatch):
    env = admin_env
    sport_id, format_id = str(uuid4()), str(uuid4())
    emails, deliveries = [], []
    original_gate = AdministrationService.require_activation
    original_restriction_gate = RestrictionService.require_activation
    monkeypatch.setattr(AdministrationService, 'require_activation', lambda self: None)
    monkeypatch.setattr(RestrictionService, 'require_activation', lambda self: None)
    monkeypatch.setattr(settings, 'UNIVERSITY_EMAIL_DOMAINS', ['kletech.ac.in'])
    monkeypatch.setattr(settings, 'JWT_SECRET_KEY', 'policy-acceptance-local-test-signing-secret')
    # Local capture only: no SMTP, external recipients, console token logs or sends.
    monkeypatch.setattr(EmailService, 'send_verification_email', staticmethod(lambda **data: deliveries.append(data)))
    password = 'FixtureOnlyPassword123'
    with Session(env.engine) as db:
        original_slots = set(db.scalars(select(CollegeTimeSlot.id)))
        db.add(Sport(id=sport_id, name='Policy fixture '+sport_id, category=SportCategory.INDOOR,
            venue_description='Existing catalog field; never displayed as a venue feature', is_active=True))
        db.flush()
        db.add(GameFormat(id=format_id, sport_id=sport_id, name='Policy fixture pair', min_players=2, max_players=4, is_active=True))
        db.commit()

    def configure(registration=True, creation=True):
        with Session(env.engine) as db:
            row = db.get(UniversitySettings, 1)
            version = row.version if row else 0
        return env.execute(command=settings_command().model_copy(update={
            'expected_version': version, 'registration_enabled': registration,
            'lobby_creation_enabled': creation}))

    def register():
        email = 'policy-'+uuid4().hex+'@kletech.ac.in'
        emails.append(email)
        with Session(env.engine, autoflush=False) as db:
            return AuthService.register_student(db, full_name='Policy acceptance student', email=email,
                password=password).user.id

    def create():
        with Session(env.engine, autoflush=False) as db:
            # A paused operation must reject this request before timetable writes.
            # Enabled creation generates the real bounded rolling window.
            now = RestrictionService(db).now()
            from app.services.slot_service import campus_today, DAILY_SLOTS, slot_code
            from datetime import timedelta
            from uuid import uuid5, NAMESPACE_URL
            code = slot_code(campus_today(now)+timedelta(days=2), DAILY_SLOTS[0][0])
            request = GameCreateRequest(game_format_id=format_id,
                starting_slot_id=uuid5(NAMESPACE_URL, 'unisport-slot:'+code), target_player_count=2)
            return GameService(db).create(db.get(User, env.ids['student']), request).id

    try:
        yield SimpleNamespace(**vars(env), configure=configure, register=register, create=create,
            deliveries=deliveries, password=password, emails=emails, original_gate=original_gate,
            original_restriction_gate=original_restriction_gate)
    finally:
        # Child cleanup runs before the reused administrator fixture removes its
        # audited settings and three UUID-scoped users, and checks all 31 tables.
        with Session(env.engine) as db:
            registered = list(db.scalars(select(User.id).where(User.email.in_(emails)))) if emails else []
            users = [*env.ids.values(), *registered]
            cleanup_user_children(db, users)
            games = select(Game.id).where(Game.creator_id == env.ids['student'], Game.game_format_id == format_id)
            for model in (GameParticipationEvent, GameLifecycleEvent, GameSlotReservation, GameParticipant):
                db.execute(delete(model).where(model.game_id.in_(games)))
            db.execute(delete(Game).where(Game.creator_id == env.ids['student'], Game.game_format_id == format_id))
            generated = set(db.scalars(select(CollegeTimeSlot.id)))-original_slots
            for ident in generated:
                assert not db.scalar(select(Game.id).where(Game.starting_slot_id == ident))
                assert not db.scalar(select(GameSlotReservation.id).where(GameSlotReservation.slot_id == ident))
            if generated:
                db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(generated)))
            if registered:
                db.execute(delete(EmailVerificationToken).where(EmailVerificationToken.user_id.in_(registered)))
                db.execute(delete(User).where(User.id.in_(registered)))
            db.execute(delete(GameFormat).where(GameFormat.id == format_id))
            db.execute(delete(Sport).where(Sport.id == sport_id))
            db.commit()
        deliveries.clear()


def test_registration_paused_creates_no_user_or_token(policy_env):
    env = policy_env
    env.configure(registration=False)
    with pytest.raises(UniversityPolicyUnavailable, match='registration.*paused'):
        env.register()
    with Session(env.engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 3
        assert db.scalar(select(func.count()).select_from(EmailVerificationToken)) == 0
    assert len(env.deliveries) == 0


def test_missing_settings_fail_closed_without_implicit_seed(policy_env):
    env = policy_env
    for operation in (env.register, env.create):
        with pytest.raises(UniversityPolicyUnavailable, match='explicit initialization'):
            operation()
    with Session(env.engine) as db:
        assert db.get(UniversitySettings, 1) is None
        assert db.scalar(select(func.count()).select_from(CollegeTimeSlot)) == 0
    assert len(env.deliveries) == 0


def test_registration_pause_preserves_verification_and_login(policy_env):
    env = policy_env
    env.configure()
    user_id = env.register()
    assert len(env.deliveries) == 1
    env.configure(registration=False)
    with Session(env.engine) as db:
        user = AuthService.verify_email(db, token=env.deliveries[0]['verification_token'])
        assert user.id == user_id and user.is_email_verified
    with Session(env.engine) as db:
        user, token, expires = AuthService.authenticate_user(db, email=env.emails[0], password=env.password)
        assert user.id == user_id
        assert bool(token) and expires > 0


def test_creation_pause_has_no_timetable_or_game_writes(policy_env):
    env = policy_env
    env.configure(creation=False)
    with pytest.raises(UniversityPolicyUnavailable, match='Lobby creation.*paused'):
        env.create()
    with Session(env.engine) as db:
        assert db.scalar(select(func.count()).select_from(Game)) == 0
        assert db.scalar(select(func.count()).select_from(CollegeTimeSlot)) == 0


def test_creation_switch_preserves_existing_game_and_restriction_gate(policy_env, monkeypatch):
    env = policy_env
    env.configure()
    ident = env.create()
    with Session(env.engine) as db:
        game = db.get(Game, ident)
        before = {column.name: getattr(game, column.name) for column in Game.__table__.columns}
    env.configure(creation=False)
    with pytest.raises(UniversityPolicyUnavailable):
        env.create()
    with Session(env.engine) as db:
        game = db.get(Game, ident)
        assert before == {column.name: getattr(game, column.name) for column in Game.__table__.columns}
    from app.services.game_service import RestrictionServiceUnavailableError
    monkeypatch.setattr(RestrictionService, 'require_activation', env.original_restriction_gate)
    with pytest.raises(RestrictionServiceUnavailableError):
        env.create()


@pytest.mark.parametrize('kind', ['registration', 'creation'])
def test_admitted_operation_commits_before_settings_disable(policy_env, monkeypatch, kind):
    env = policy_env
    env.configure()
    admitted, release, update_started, update_done = Event(), Event(), Event(), Event()
    method = 'require_registration' if kind == 'registration' else 'require_lobby_creation'
    original = getattr(UniversityPolicyService, method)
    def hold(service):
        original(service)
        admitted.set()
        assert release.wait(10), 'Timed out waiting for supervised admission release'
    monkeypatch.setattr(UniversityPolicyService, method, hold)
    def updating(connection, cursor, statement, parameters, context, executemany):
        if 'university_settings' in statement.lower() and 'FOR UPDATE' in statement.upper():
            update_started.set()
    def disable():
        try:
            env.configure(registration=kind != 'registration', creation=kind != 'creation')
        finally:
            update_done.set()
    event.listen(env.engine, 'before_cursor_execute', updating)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            operation = pool.submit(env.register if kind == 'registration' else env.create)
            try:
                assert admitted.wait(10)
                update = pool.submit(disable)
                assert update_started.wait(10)
                assert not update_done.wait(.25), 'Disable must wait for the admitted transaction'
            finally:
                release.set()
            assert operation.result(timeout=20)
            update.result(timeout=20)
        monkeypatch.setattr(UniversityPolicyService, method, original)
        with pytest.raises(UniversityPolicyUnavailable, match='paused'):
            (env.register if kind == 'registration' else env.create)()
    finally:
        release.set()
        event.remove(env.engine, 'before_cursor_execute', updating)


@pytest.mark.parametrize('kind', ['registration', 'creation'])
def test_current_policy_rejects_after_disable_despite_stale_identity(policy_env, kind):
    env = policy_env
    env.configure()
    with Session(env.engine) as db:
        previous = db.get(UniversitySettings, 1)
        assert previous.registration_enabled and previous.lobby_creation_enabled
        env.configure(registration=kind != 'registration', creation=kind != 'creation')
        operation = (UniversityPolicyService(db).require_registration if kind == 'registration'
            else UniversityPolicyService(db).require_lobby_creation)
        with pytest.raises(UniversityPolicyUnavailable, match='paused'):
            operation()
        assert not getattr(previous, kind+'_enabled' if kind == 'registration' else 'lobby_creation_enabled')
