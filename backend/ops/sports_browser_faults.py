"""One-shot faults for the approved test browser server, never application code."""
import argparse
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'.local-ops/setup/sports-browser-fault.json'
CONSUMED=ROOT/'.local-ops/setup/sports-browser-fault.consumed.json'
MODES={'slow_users':('GET','/api/v1/admin/users'),
       'fail_users':('GET','/api/v1/admin/users'),
       'settings_response_timeout':('PUT','/api/v1/admin/settings')}


def take_fault(method,path):
    if CONTROL.is_symlink() or CONTROL.parent.is_symlink():raise RuntimeError('Unsafe test control path.')
    try:value=json.loads(CONTROL.read_text(encoding='utf-8'))
    except FileNotFoundError:return None
    if not isinstance(value,dict) or set(value)!={'mode'} or value['mode'] not in MODES:
        raise RuntimeError('Invalid browser test fault control.')
    mode=value['mode']
    if MODES[mode]!=(method,path):return None
    try:CONTROL.replace(CONSUMED)
    except FileNotFoundError:return None # Another request already consumed it.
    return mode


async def apply_fault(mode,request,call_next,*,sleep):
    if mode is None:return await call_next(request)
    if mode=='fail_users':
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=503,content={'detail':'Synthetic browser acceptance read failure.'})
    if mode=='slow_users':
        await sleep(3)
        return await call_next(request)
    if mode=='settings_response_timeout':
        response=await call_next(request)
        # Delay only successful responses, after the real command has committed.
        # The real frontend aborts at 15s; retry must be explicit and idempotent.
        if 200<=response.status_code<300:await sleep(20)
        return response
    raise RuntimeError('Unknown browser fault.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm',choices=tuple(MODES));args=parser.parse_args()
    if args.arm is None:
        print(json.dumps({'status':'PLAN_ONLY','modes':list(MODES),'database_connections':0}));return 0
    if any(os.getenv(k)!='YES' for k in ('SPORTS_BROWSER_WRITE_APPROVED','SPORTS_BROWSER_TEST_EXCLUSIVE')):
        parser.error('Approved browser action scope required.')
    state=ROOT/'.local-ops/setup/sports-browser.json'
    if not state.exists() or json.loads(state.read_text())['target']!='unisport_ai_test':
        raise RuntimeError('Active exclusive test fixture receipt required.')
    if CONTROL.exists() or CONTROL.is_symlink():raise RuntimeError('Prior fault is still armed; review before replacement.')
    from ops.initialize_staff_catalog import private_path
    private_path(CONTROL)
    with CONTROL.open('x',encoding='utf-8') as out:json.dump({'mode':args.arm},out)
    print(json.dumps({'armed':args.arm,'test_only':True}))
    return 0


if __name__=='__main__':raise SystemExit(main())
