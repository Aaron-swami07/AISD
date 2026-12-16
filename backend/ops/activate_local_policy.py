"""Locally authenticated, audited activation of registration and lobby creation."""
import getpass,json,logging,sys
from pathlib import Path
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]


def main():
    if not sys.stdin.isatty():raise RuntimeError('Local interactive Administrator authentication required.')
    from ops.run_local_stack import healthy_status
    healthy_status()
    from app.core.config import settings
    if settings.DB_NAME!='unisport_ai' or settings.EMAIL_DELIVERY_MODE!='console':raise RuntimeError('Unexpected local target.')
    from sqlalchemy.orm import Session
    from app.db.session import engine,read_engine
    from app.services.auth_service import AuthService
    from app.core.security import decode_access_token
    from app.models.administration import UniversitySettings
    from app.schemas.administration import SettingsCommand
    from app.services.administration import AdministrationService
    from app.services.deployment_scope import startup_evidence,POLICY,ADMIN_READ,ADMIN_WRITE
    email=input('Administrator email [unisport.admin@kletech.ac.in]: ').strip() or 'unisport.admin@kletech.ac.in'
    password=getpass.getpass('Existing Administrator password (hidden): ')
    try:
        with Session(read_engine) as db:
            user,jwt,_=AuthService.authenticate_user(db,email=email,password=password)
            if user.role.value!='ADMINISTRATOR' or decode_access_token(jwt)['sub']!=user.id:
                raise RuntimeError('Current Administrator authority required.')
            actor=user.id
            row=db.get(UniversitySettings,1)
            version=row.version
            values=dict(campus_name=row.campus_name,announcement=row.announcement)
            enabled=row.registration_enabled and row.lobby_creation_enabled
            db.rollback()
    finally:password=jwt=None
    if not enabled:
        healthy_status()
        command=SettingsCommand(request_id=str(uuid4()),expected_version=version,
            reason='Owner-approved full local application activation; console verification and supervised lifecycle worker.',
            registration_enabled=True,lobby_creation_enabled=True,**values)
        with startup_evidence(engine,capabilities={POLICY,ADMIN_READ,ADMIN_WRITE}),Session(engine) as db:
            AdministrationService(db).execute(actor_id=actor,command=command)
        version+=1
    report=dict(status='ACTIVE',registration_enabled=True,lobby_creation_enabled=True,settings_version=version,
        settings_audit_created=not enabled,migrations=0,external_emails=0)
    (ROOT/'.local-ops/setup/local-policy-activation-result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:main()
    except Exception as exc:
        report={'status':'STOPPED','error_type':type(exc).__name__,'details_redacted':True}
        try:(ROOT/'.local-ops/setup/local-policy-activation-result.json').write_text(json.dumps(report))
        except OSError:pass
        print(json.dumps(report),flush=True)
        raise SystemExit(1) from None
