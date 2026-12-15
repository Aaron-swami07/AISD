"""Prepared final cross-service races. Requires new owner fixture-write approval."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from tests.test_real_restrictions_mysql import real_scenario, scenario, prepare_action, invoke
from tests.test_administration_unit import AcceptedAdministration, settings_command, access_command
from tests.test_activation_acceptance_mysql import request_for
from app.models.administration import AdministrativeAuditEvent, UniversitySettings
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.models.game import Game, GameParticipant
from app.models.user import User
from app.services.administration import AdminConflict, AdminUnavailable
from app.services.game_service import GameService, GameCreatorNotAuthorizedError, GameLockUnavailableError, GameOwnershipLimitError
from app.services.leave_recovery import RecoveryNotFoundError
from app.services.ownership import OwnershipConflict
from app.services.waitlist import WaitlistConflict

pytestmark = pytest.mark.integration


@pytest.fixture
def cross_case(request):
    if os.getenv('CROSS_SERVICE_MYSQL_WRITE_APPROVED') != '1':
        pytest.skip('Explicit cross-service fixture-write approval required.')
    engine, ids, _ = request.getfixturevalue('real_scenario')
    administrator = str(uuid4())
    with Session(engine) as db:
        db.add(User(id=administrator, full_name='Cross-service fixture administrator', email=administrator+'@kletech.ac.in',
            password_hash='unused-test-fixture-hash', role=UserRole.ADMINISTRATOR, is_active=True, is_email_verified=True))
        db.commit()
    try:
        with Session(engine, autoflush=False) as db:
            AcceptedAdministration(db).execute(actor_id=administrator, command=settings_command().model_copy(update={'lobby_creation_enabled':True}))
        yield engine, ids, administrator
    finally:
        with Session(engine) as db:
            db.execute(delete(AdministrativeAuditEvent).where(AdministrativeAuditEvent.actor_user_id == administrator))
            db.execute(delete(UniversitySettings).where(UniversitySettings.id == 1, UniversitySettings.updated_by_user_id == administrator))
            db.execute(delete(User).where(User.id == administrator))
            db.commit()


def explicit_retry(operation, error):
    # Documented unavailable responses are retried as complete commands, never
    # counted as successful race outcomes. Access retains one stable request ID.
    for attempt in range(3):
        try:
            return operation()
        except error:
            if attempt == 2:
                raise
            time.sleep(.01)


def concurrently(first, second):
    barrier = Barrier(2)
    def run(operation):
        barrier.wait(timeout=10)
        return operation()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, operation) for operation in (first, second)]
        return [future.result(timeout=30) for future in futures]


@pytest.mark.parametrize('operation', ['join', 'claim', 'recovery', 'ownership'])
@pytest.mark.parametrize('change', ['deactivate', 'promote'])
def test_access_changes_vs_new_commitments_preserve_authority(cross_case, operation, change):
    engine, ids, administrator = cross_case
    if operation != 'recovery':
        prepare_action(engine, ids, operation)
    command = access_command(role='STUDENT' if change == 'deactivate' else 'SPORTS_COORDINATOR', is_active=change != 'deactivate')
    def access():
        def run():
            with Session(engine, autoflush=False) as db:
                try:
                    AcceptedAdministration(db).execute(actor_id=administrator, target_id=ids['first'], command=command)
                    return 'CHANGED'
                except AdminConflict:
                    return 'COMMITMENT_PROTECTED'
        return explicit_retry(run, AdminUnavailable)
    def commit():
        def run():
            try:
                result = invoke(engine, ids, operation)
                if operation == 'recovery':
                    assert result['outcome'] == 'RESTORED'
                return 'COMMITTED'
            except (GameCreatorNotAuthorizedError, RecoveryNotFoundError, WaitlistConflict, OwnershipConflict):
                return 'ACCESS_REJECTED'
        return explicit_retry(run, GameLockUnavailableError)
    changed, committed = concurrently(access, commit)
    assert (changed, committed) in {('CHANGED', 'ACCESS_REJECTED'), ('COMMITMENT_PROTECTED', 'COMMITTED')}
    with Session(engine) as db:
        actor = db.get(User, ids['first'])
        member = db.scalar(select(GameParticipant).where(GameParticipant.game_id == ids['game'], GameParticipant.user_id == actor.id))
        is_member = member is not None and member.status == ParticipantStatus.CONFIRMED
        assert is_member == (committed == 'COMMITTED')
        if is_member:
            assert actor.is_active and actor.role == UserRole.STUDENT
        else:
            assert actor.is_active == (change != 'deactivate')
            assert actor.role == (UserRole.STUDENT if change == 'deactivate' else UserRole.SPORTS_COORDINATOR)
        if operation == 'ownership':
            assert changed == 'COMMITMENT_PROTECTED' and committed == 'COMMITTED'  # Existing membership already protects access.
            assert db.get(Game, ids['game']).current_owner_id == actor.id
        audits = db.scalar(select(func.count()).select_from(AdministrativeAuditEvent).where(AdministrativeAuditEvent.target_user_id == actor.id))
        assert audits == (1 if changed == 'CHANGED' else 0)


def test_creation_vs_ownership_claim_shares_two_game_limit(cross_case):
    engine, ids, _ = cross_case
    prepare_action(engine, ids, 'ownership')
    with Session(engine) as db:
        GameService(db).create(db.get(User, ids['first']), request_for(db, ids, 0))
    def create():
        def run():
            with Session(engine) as db:
                try:
                    GameService(db).create(db.get(User, ids['first']), request_for(db, ids, 1))
                    return 'CREATED'
                except GameOwnershipLimitError:
                    return 'LIMIT'
        return explicit_retry(run, GameLockUnavailableError)
    def claim():
        try:
            invoke(engine, ids, 'ownership')
            return 'CLAIMED'
        except OwnershipConflict as exc:
            assert 'two' in str(exc)
            return 'LIMIT'
    created, claimed = concurrently(create, claim)
    assert (created, claimed) in {('CREATED', 'LIMIT'), ('LIMIT', 'CLAIMED')}
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Game).where(
            func.coalesce(Game.current_owner_id, Game.creator_id) == ids['first'],
            Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)))) == 2
