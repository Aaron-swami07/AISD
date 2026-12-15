"""Actual ops supervisor on approved test fixtures; never installs a service."""
from datetime import timedelta
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.test_worker_mysql import worker_case,real_scenario,scenario,setup_clock
from tests.supervised_worker_harness import module_command
from app.models.game import Game,GameLifecycleEvent
from app.models.enums import GameStatus
from app.models.notifications import NotificationDelivery
from app.services.lifecycle import database_now

pytestmark=pytest.mark.integration
ROOT=Path(__file__).resolve().parents[1]


def wait_for(check,timeout=45):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        result=check()
        if result:return result
        time.sleep(.2)
    raise AssertionError('Operational supervisor state timed out; inspect private logs locally.')


@pytest.mark.parametrize('crash',[False,True],ids=['heartbeat_duplicate_graceful_stop','crash_restart_lifecycle_idempotency'])
def test_operational_supervisor(worker_case,crash):
    assert os.getenv('OPERATIONAL_SUPERVISOR_WRITE_APPROVED')=='YES'
    engine,ids=worker_case;assert engine.url.database=='unisport_ai_test'
    cutoff=setup_clock(engine,ids)
    with Session(engine) as db,db.begin():
        game=db.get(Game,ids['game']);now=database_now(db)
        game.scheduled_start_at=now-timedelta(hours=2);game.actual_end_at=now-timedelta(hours=1)
        game.readiness_checked_at=now-timedelta(hours=6);game.readiness_player_count=2
    control=ROOT/'.local-ops/setup'/('worker-test-'+uuid4().hex)
    status=control/'status.json';stop=control/'supervisor.stop'
    env=os.environ.copy();env.update(WORKER_TEST_START_APPROVED='YES',PYTHONUNBUFFERED='1')
    command=module_command('ops.supervise_worker','--run','--test-database','--test-control',str(control),'--since',cutoff.isoformat())
    process=subprocess.Popen(command,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    def state():
        try:return json.loads(status.read_text())
        except (FileNotFoundError,json.JSONDecodeError):return {}
    try:
        first=wait_for(lambda:state() if state().get('state')=='RUNNING' else None)
        assert first['supervisor_pid']==process.pid and first['transport']=='disabled'
        assert first['heartbeat_age_seconds'] is not None
        if crash:
            assert process.poll() is None and first['worker_pid']!=process.pid
            os.kill(first['worker_pid'],signal.SIGTERM)  # Only this test-owned actual child.
            second=wait_for(lambda:state() if state().get('state')=='RUNNING' and state().get('restarts')==1 else None)
            assert second['worker_pid']!=first['worker_pid']
        else:
            duplicate=subprocess.run(command,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=20,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            assert duplicate.returncode!=0
            assert state()['worker_pid']==first['worker_pid'] and process.poll() is None
        stop.touch();assert process.wait(timeout=55)==0
        final=state();assert final['state']=='STOPPED' and not final['forced_shutdown']
        with Session(engine) as db:
            assert db.get(Game,ids['game']).status is GameStatus.COMPLETED
            events=list(db.scalars(select(GameLifecycleEvent.event_type).where(
                GameLifecycleEvent.game_id==ids['game'],GameLifecycleEvent.event_type.in_(['GAME_STARTED','GAME_COMPLETED']))))
            assert sorted(events)==['GAME_COMPLETED','GAME_STARTED']
            assert not list(db.scalars(select(NotificationDelivery.id).where(NotificationDelivery.status=='SENT')))
    finally:
        if control.exists():
            stop.touch();(control/'worker.stop').touch()
        try:process.wait(timeout=55)
        except subprocess.TimeoutExpired:
            process.kill();process.wait(timeout=10)
        # Keep private logs/status for safe diagnosis, not credentials or fixtures.
