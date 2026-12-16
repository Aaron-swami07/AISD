"""Owner-only, local-demo verification delivery; never prints a token or URL."""
from datetime import datetime,timedelta,timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def private_directory():
    from ops.initialize_staff_catalog import protect_private_parent
    protect_private_parent()
    return ROOT/'.local-ops/setup'


def receipt_path(email):
    from ops.initialize_staff_catalog import private_path
    key=hashlib.sha256(email.strip().lower().encode()).hexdigest()
    return private_path(private_directory()/('verification-'+key+'.json'))


def store_verification(*,recipient_email,verification_token,expires_in_minutes):
    from app.core.config import settings,ALLOWED_CONSOLE_EMAIL_ENVS
    if settings.APP_ENV.lower() not in ALLOWED_CONSOLE_EMAIL_ENVS or settings.EMAIL_DELIVERY_MODE!='console':
        raise RuntimeError('Local delivery is not allowed in this environment.')
    target=receipt_path(recipient_email)
    temporary=target.with_name('verification-pending-'+uuid4().hex+'.json')
    try:
        with temporary.open('x',encoding='utf-8') as output:
            json.dump(dict(email=recipient_email.strip().lower(),token=verification_token,
                expires_at=(datetime.now(timezone.utc)+timedelta(minutes=expires_in_minutes)).isoformat()),output)
        temporary.replace(target)
        # A successful return means the owner-only local receipt exists.
        if not target.is_file():raise RuntimeError('Local delivery was not retained.')
    finally:temporary.unlink(missing_ok=True)


def read_local_token(email):
    record=json.loads(receipt_path(email).read_text(encoding='utf-8'))
    if record['email']!=email.strip().lower() or datetime.fromisoformat(record['expires_at'])<=datetime.now(timezone.utc):
        raise RuntimeError('Request a fresh local verification link.')
    return record['token']


def main():
    import sys,webbrowser
    from app.services.email_service import EmailService
    if not sys.stdin.isatty():raise RuntimeError('Run locally in an interactive terminal.')
    email=input('University email for local demo verification: ').strip().lower()
    token=read_local_token(email)
    url=EmailService.build_verification_url(token)
    from urllib.parse import urlsplit
    if urlsplit(url).hostname not in ('127.0.0.1','localhost'):raise RuntimeError('Loopback verification URL required.')
    webbrowser.open(url);token=url=None
    print('Verification page opened locally. Complete verification there; no external email was sent.')


if __name__=='__main__':
    try:main()
    except Exception:
        print('Local verification link unavailable. Request a new link and retry locally; details redacted.')
        raise SystemExit(1) from None
