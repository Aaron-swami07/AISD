"""Allowlisted diagnostic snapshots: never serialize exceptions, args or inputs."""
from contextvars import ContextVar
from datetime import datetime,timezone
import json
from pathlib import Path
from uuid import uuid4

STAGES=frozenset(('START','ARGUMENTS','PROPOSAL_LOAD','PROPOSAL_VALIDATION','PRIVATE_PATHS',
    'DIRECTORY_PROTECTION','BATCH_PREPARATION','BATCH_VALIDATION','CONFIGURATION',
    'ENGINE_CONFIGURATION','DATABASE_CONNECT','DATABASE_TARGET_CHECK','INITIALIZER_LOCK',
    'SCHEMA_CHECK','EXISTING_RECORD_CHECK','INTERACTIVE_INPUT_CHECK','TRANSACTION',
    'TRANSACTION_RECHECK','PARENT_INSERTS','FORMAT_INSERTS','COMMIT','RECEIPT_PUBLICATION',
    'LOCK_RELEASE','CONNECTION_CLOSE','ENGINE_CLOSE','COMPLETED',
    *(role+'_'+step for role in ('ADMINISTRATOR','SPORTS_COORDINATOR')
      for step in ('PASSWORD_ENTRY','PASSWORD_CONFIRMATION','PASSWORD_VALIDATION','PASSWORD_HASHING'))))
CODES=frozenset(('NONE','ARGUMENTS_INVALID','PROPOSAL_INVALID','POLICY_NOT_PAUSED','CATALOG_NOT_APPROVED',
    'BATCH_INVALID','BATCH_DIGEST_MISMATCH','BATCH_TARGET_MISMATCH','PRIVATE_PATH_REJECTED',
    'DIRECTORY_PROTECTION_FAILED','CONFIGURATION_INVALID','CONSOLE_MODE_REQUIRED','STAFF_DOMAIN_REJECTED',
    'DATABASE_TARGET_MISMATCH','INITIALIZER_BUSY','SCHEMA_NOT_READY','OWNED_RECORD_CHANGED',
    'PARTIAL_BATCH','EMAIL_COLLISION','CATALOG_COLLISION','SETTINGS_ALREADY_EXIST','INTERACTIVE_INPUT_REQUIRED',
    'PASSWORD_CONFIRMATION_MISMATCH','PASSWORD_POLICY_REJECTED','STAFF_PASSWORD_TOO_SHORT',
    'PASSWORD_HASHING_FAILED','HASHES_MISSING','HASH_FORMAT_INVALID','SQL_SCOPE_REJECTED',
    'BATCH_CHANGED_DURING_INPUT','DATABASE_CONFLICT','DATABASE_UNAVAILABLE','DATABASE_ERROR',
    'RECEIPT_WRITE_FAILED','DIAGNOSTIC_WRITE_FAILED','FILE_ACCESS_FAILED','INPUT_CANCELLED',
    'SETUP_CONFLICT','UNEXPECTED_ERROR'))
EXCEPTIONS=frozenset(('SetupConflict','ValidationError','ValueError','OSError','PermissionError',
    'FileNotFoundError','IntegrityError','OperationalError','DBAPIError','RuntimeError','KeyboardInterrupt','EOFError'))
COMMITS=frozenset(('NOT_STARTED','UNKNOWN_CHECK_READ_ONLY','COMMITTED','EXISTING_BATCH_MATCHED'))
STATUSES=frozenset(('RUNNING','SUCCEEDED','FAILED'))
OPERATIONS=frozenset(('UNRESOLVED','PREVIEW','PREPARE_BATCH','APPLY'))
CLEANUP_CODES=frozenset(('LOCK_RELEASE_FAILED','CONNECTION_CLOSE_FAILED','ENGINE_CLOSE_FAILED'))
CURRENT=ContextVar('initializer_diagnostic',default=None)


class Diagnostics:
    def __init__(self):
        self.run_id=str(uuid4());self.stage='START';self.commit_state='NOT_STARTED'
        self.path=None;self.events=[];self.completed=False;self.log_failed=False;self.cleanup_issues=[];self.operation='UNRESOLVED'

    def mark(self,stage,*,persist=True):
        if stage not in STAGES:raise ValueError('Unknown diagnostic stage.')
        self.stage=stage
        self.events.append({'stage':stage,'utc':datetime.now(timezone.utc).isoformat()})
        self.events=self.events[-64:]
        if persist:self.write(self.payload('RUNNING','NONE',None))

    def payload(self,status,code,exception):
        return dict(schema_version=1,run_id=self.run_id,status=status if status in STATUSES else 'FAILED',stage=self.stage if self.stage in STAGES else 'START',
            operation=self.operation if self.operation in OPERATIONS else 'UNRESOLVED',
            error_code=code if code in CODES else 'UNEXPECTED_ERROR',
            exception_type=exception if exception in EXCEPTIONS else ('Other' if exception else None),
            commit_state=self.commit_state if self.commit_state in COMMITS else 'UNKNOWN_CHECK_READ_ONLY',automatic_retry_permitted=False,
            cleanup_issues=[code for code in self.cleanup_issues if code in CLEANUP_CODES],
            utc=datetime.now(timezone.utc).isoformat(),events=list(self.events),details_redacted=True)

    def write(self,payload):
        if self.path is None:return
        pending=self.path.with_suffix('.pending')
        try:
            if self.path.is_symlink() or (hasattr(self.path,'is_junction') and self.path.is_junction()):
                raise OSError('Unsafe diagnostic destination.')
            with pending.open('x',encoding='utf-8') as output:output.write(json.dumps(payload,indent=2)+'\n')
            pending.replace(self.path)
        except OSError:
            self.log_failed=True
            raise

    def finish(self,status,code='NONE',exception=None):
        self.completed=True
        payload=self.payload(status,code,exception)
        try:self.write(payload)
        except OSError:
            payload['diagnostic_file_written']=False
        return payload


def mark(stage):
    diagnostic=CURRENT.get()
    if diagnostic is not None:diagnostic.mark(stage)


def commit(state):
    if state not in COMMITS:raise ValueError('Unknown commit state.')
    diagnostic=CURRENT.get()
    if diagnostic is not None:diagnostic.commit_state=state


def error_code(exc,diagnostic):
    if diagnostic.log_failed:return 'DIAGNOSTIC_WRITE_FAILED'
    candidate=vars(exc).get('safe_code')
    if isinstance(candidate,str) and candidate in CODES:return candidate
    name=type(exc).__name__
    if name=='ValidationError':return 'CONFIGURATION_INVALID' if diagnostic.stage=='CONFIGURATION' else 'PROPOSAL_INVALID'
    if name=='IntegrityError':return 'DATABASE_CONFLICT'
    if name=='OperationalError':return 'DATABASE_UNAVAILABLE'
    if name=='DBAPIError':return 'DATABASE_ERROR'
    if isinstance(exc,(KeyboardInterrupt,EOFError)):return 'INPUT_CANCELLED'
    if isinstance(exc,ValueError) and diagnostic.stage.endswith('PASSWORD_VALIDATION'):return 'PASSWORD_POLICY_REJECTED'
    if diagnostic.stage.endswith('PASSWORD_HASHING'):return 'PASSWORD_HASHING_FAILED'
    if isinstance(exc,OSError):return 'RECEIPT_WRITE_FAILED' if diagnostic.stage=='RECEIPT_PUBLICATION' else 'FILE_ACCESS_FAILED'
    if diagnostic.stage=='SCHEMA_CHECK':return 'SCHEMA_NOT_READY'
    return 'UNEXPECTED_ERROR'
