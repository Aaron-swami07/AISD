"""Real subprocess supervisor acceptance. Collection never starts processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import timedelta
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.test_worker_mysql import worker_case,real_scenario,scenario,setup_clock
from app.models.game import Game,GameLifecycleEvent
from app.models.enums import GameStatus
from app.models.notifications import NotificationDelivery
from app.services.lifecycle import database_now
from tests.supervised_worker_harness import module_command

pytestmark=pytest.mark.integration


def wait_until(predicate,*,timeout=40):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        value=predicate()
        if value:return value
        time.sleep(.2)
    raise AssertionError("Supervised worker condition did not complete before timeout.")


def test_supervised_worker_restart_shutdown_and_idempotency(worker_case,tmp_path):
    if os.getenv("TEST_DB_ALLOW_SUPERVISED_WRITES")!="YES":
        pytest.skip("Explicit TEST_DB_ALLOW_SUPERVISED_WRITES=YES approval is required.")
    engine,ids=worker_case
    assert engine.url.database=="unisport_ai_test"
    cutoff=setup_clock(engine,ids)
    with Session(engine) as db:
        game=db.get(Game,ids["game"]);now=database_now(db)
        game.scheduled_start_at=now-timedelta(hours=2);game.actual_end_at=now-timedelta(hours=1)
        game.readiness_checked_at=now-timedelta(hours=6);game.readiness_player_count=2
        db.commit()
    stop=tmp_path/"supervisor.stop";crash=tmp_path/"inject-crash";status=tmp_path/"status.json";log=tmp_path/"worker.log"
    env=os.environ.copy()
    env.update(SUPERVISED_WORKER_ACCEPTANCE="YES",DB_HOST="127.0.0.1",DB_PORT="1",
        DB_USER="disabled_for_acceptance",DB_PASSWORD="disabled_for_acceptance",DEBUG="false",PYTHONUNBUFFERED="1")
    command=module_command("tests.supervised_worker_harness","--stop-file",str(stop),
        "--crash-file",str(crash),"--status-file",str(status),"--since",cutoff.isoformat())
    flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
    def state():
        try:return json.loads(status.read_text(encoding="utf-8"))
        except (FileNotFoundError,json.JSONDecodeError):return {}
    def log_text():return log.read_text(encoding="utf-8",errors="replace") if log.exists() else ""
    with log.open("w",encoding="utf-8") as output:
        process=subprocess.Popen(command,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,creationflags=flags)
        try:
            first=wait_until(lambda:state() if state().get("state")=="RUNNING" else None)
            assert first["supervisor_pid"]==process.pid
            wait_until(lambda:"Worker heartbeat" in log_text())
            with Session(engine) as db:
                assert db.get(Game,ids["game"]).status is GameStatus.COMPLETED
            crash.touch()
            second=wait_until(lambda:state() if state().get("state")=="RUNNING" and state().get("restarts")==1 else None)
            assert second["worker_pid"]!=first["worker_pid"]
            wait_until(lambda:log_text().count("Worker heartbeat")>=2 and f"Worker started pid={second['worker_pid']}" in log_text())
            # Wait for the restarted process's own pass, not the first child's logs.
            offset=log_text().index(f"Worker started pid={second['worker_pid']}")
            wait_until(lambda:"Worker heartbeat" in log_text()[offset:])
            stop.touch();assert process.wait(timeout=40)==0
            assert state().get("state")=="STOPPED" and not state().get("forced_shutdown")
            assert f"Worker stopped cleanly pid={second['worker_pid']}" in log_text()
            with Session(engine) as db:
                events=list(db.scalars(select(GameLifecycleEvent.event_type).where(GameLifecycleEvent.game_id==ids["game"],GameLifecycleEvent.event_type.in_(["GAME_STARTED","GAME_COMPLETED"]))))
                assert sorted(events)==["GAME_COMPLETED","GAME_STARTED"]
                assert not list(db.scalars(select(NotificationDelivery.id).where(NotificationDelivery.status=="SENT")))
        finally:
            stop.touch()
            # Also stop the child if the test supervisor itself becomes stuck.
            (tmp_path/"worker.stop").touch()
            try:process.wait(timeout=40)
            except subprocess.TimeoutExpired:
                process.kill();process.wait(timeout=10)
