"""Test-only supervisor for the real worker; never installs a Windows service.

Must be launched only under explicit approval for the worker's DB writes.
Transport is disabled, application DB credentials are disabled, and every child
is managed through its Popen handle. Control paths are test-owned temporary files.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def module_command(module,*arguments):
    """Launch the real interpreter on Windows, not the venv redirector.

    Windows venv python.exe can spawn another interpreter with a different PID.
    Preserve this process's import paths while giving Popen the actual worker
    handle, so kill/wait/restart refer to the worker rather than its launcher.
    Arguments are an argv list, never a shell command or credential payload.
    """
    executable=getattr(sys,"_base_executable",sys.executable) if os.name=="nt" else sys.executable
    bootstrap=(f"import runpy,sys;sys.path[:]={sys.path!r};"
               f"sys.argv=[{module!r}]+sys.argv[1:];runpy.run_module({module!r},run_name='__main__')")
    return [executable,"-u","-c",bootstrap,*arguments]


def run(args):
    if os.environ.get("SUPERVISED_WORKER_ACCEPTANCE")!="YES":
        raise RuntimeError("Explicit supervised test-write approval is required.")
    if os.environ.get("TEST_DB_NAME")!="unisport_ai_test":
        raise RuntimeError("Dedicated test database required.")
    if os.environ.get("DB_PORT")!="1":
        raise RuntimeError("Application database connections must be disabled.")
    stop=Path(args.stop_file);crash=Path(args.crash_file);status=Path(args.status_file)
    child_stop=status.with_name("worker.stop")
    process=None;restarts=0;forced=False
    def publish(state):
        value=dict(supervisor_pid=os.getpid(),worker_pid=process.pid if process else None,
                   restarts=restarts,state=state,forced_shutdown=forced)
        temporary=status.with_suffix(".pending")
        temporary.write_text(json.dumps(value),encoding="utf-8");temporary.replace(status)
    command=module_command("app.worker","--test-database","--allow-writes",
             "--since",args.since,"--interval","1","--batch-size","50","--stop-file",str(child_stop))
    flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
    try:
        while not stop.exists():
            if process is None or process.poll() is not None:
                if process is not None:
                    if process.returncode==0:
                        publish("UNEXPECTED_CLEAN_EXIT");return 2
                    restarts+=1
                    if restarts>3:publish("RESTART_LIMIT");return 3
                    time.sleep(min(restarts,3))
                process=subprocess.Popen(command,stdin=subprocess.DEVNULL,creationflags=flags)
                publish("RUNNING")
            if crash.exists():
                crash.unlink()
                # Only this supervisor's current child is terminated.
                process.kill();process.wait(timeout=10)
                publish("CRASH_INJECTED")
            time.sleep(.1)
    finally:
        if process is not None and process.poll() is None:
            child_stop.touch()
            try:process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                forced=True;process.kill();process.wait(timeout=10)
        publish("STOPPED")
    return 0


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("stop-file","crash-file","status-file","since"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(run(parser.parse_args()))
