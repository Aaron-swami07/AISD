"""Hidden-input staff password policy check only. No provisioning/database code.

Reports fixed rule codes, never passwords, lengths, hashes or credentials.
Does not run the initializer, authenticate an account, or change verification.
"""
from contextlib import contextmanager
from datetime import datetime,timezone
import getpass
import json
from pathlib import Path
import socket
import sys
from ops.initialize_staff_catalog import MIN_STAFF_PASSWORD_LENGTH

ROOT=Path(__file__).resolve().parents[1]
MESSAGES={
    'PASSWORD_CONFIRMATION_MISMATCH':'The two entries do not match.',
    'STAFF_PASSWORD_TOO_SHORT':f'Use at least {MIN_STAFF_PASSWORD_LENGTH} characters (more than 8).',
    'PASSWORD_TOO_LONG':'Use no more than 128 characters.',
    'PASSWORD_LETTER_REQUIRED':'Include at least one letter.',
    'PASSWORD_NUMBER_REQUIRED':'Include at least one number.',
    'PASSWORD_BLANK':'The password must not be blank.',
    'POLICY_REJECTED_OTHER':'The existing validator rejected this password; no value was logged.'}


@contextmanager
def network_disabled():
    def blocked(*_args,**_kwargs):raise RuntimeError('Network prohibited in local password checker.')
    targets=[(socket,'create_connection'),(socket.socket,'connect'),(socket.socket,'connect_ex')]
    saved=[(obj,name,getattr(obj,name)) for obj,name in targets]
    try:
        for obj,name,_ in saved:setattr(obj,name,blocked)
        yield
    finally:
        for obj,name,value in saved:setattr(obj,name,value)


def policy_codes(secret,confirmation):
    if secret!=confirmation:return ['PASSWORD_CONFIRMATION_MISMATCH']
    from ops.initialize_staff_catalog import validate_secret,SetupConflict
    try:validate_secret(secret)
    except (ValueError,SetupConflict):
        codes=[]
        if len(secret)<MIN_STAFF_PASSWORD_LENGTH:codes.append('STAFF_PASSWORD_TOO_SHORT')
        if len(secret)>128:codes.append('PASSWORD_TOO_LONG')
        if not secret.strip():codes.append('PASSWORD_BLANK')
        if not any(c.isalpha() for c in secret):codes.append('PASSWORD_LETTER_REQUIRED')
        if not any(c.isdigit() for c in secret):codes.append('PASSWORD_NUMBER_REQUIRED')
        return codes or ['POLICY_REJECTED_OTHER']
    return []


def main():
    if sys.argv[1:]!=['--check']:
        print('Local password-only check: run with --check in a local interactive terminal. No database actions.')
        return 2
    if not sys.stdin.isatty():
        print(json.dumps({'status':'INTERACTIVE_INPUT_REQUIRED','database_connections':0}));return 2
    result={'mode':'LOCAL_PASSWORD_POLICY_ONLY','roles':{},'database_connections':0,'database_writes':0,
            'initializer_invoked':False,'credentials_saved':False,'emails_sent':0,'activation':False,
            'policy_minimum_characters':MIN_STAFF_PASSWORD_LENGTH}
    with network_disabled():
        print('PASSWORD POLICY CHECK ONLY. No accounts will be created or changed.')
        for role in ('ADMINISTRATOR','SPORTS_COORDINATOR'):
            secret=confirmation=None
            try:
                secret=getpass.getpass(role+' candidate password (hidden): ')
                confirmation=getpass.getpass('Confirm candidate (hidden): ')
                codes=policy_codes(secret,confirmation)
                result['roles'][role]={'valid':not codes,'rule_codes':codes}
                for code in codes:print(MESSAGES[code])
                if not codes:print(role+': existing staff policy passed. No database action performed.')
            finally:secret=confirmation=None
    result['utc_completed']=datetime.now(timezone.utc).isoformat()
    report=ROOT/'.local-ops/setup/password-policy-check-result.json'
    if report.parent.is_symlink() or report.is_symlink():raise RuntimeError('Unsafe local result path.')
    report.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print('Only policy result codes were saved. Return to chat; no database retry has occurred.')
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except BaseException as exc:
        if isinstance(exc,SystemExit):raise
        print(json.dumps({'local_check_failed':True,'details_redacted':True,'database_writes':0}))
        raise SystemExit(1) from None
