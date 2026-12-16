"""Prepare the local activation bundle from the accepted sports proposal."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import textwrap
from ops.prospective_inspection import Overlay
from ops.prospective_sports import verified_sources
from ops.prepare_sports_patch import replace

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'ops/local-activation.manifest.json'


def sources():
    result=verified_sources()
    path='app/services/auth_service.py';source=(ROOT/path).read_text(encoding='utf-8')
    start=source.index('        user_repo = UserRepository(db)',source.index('    def register_student('))
    end=source.index('        verification_email_sent = True',start)
    block=source[start:end]
    old='''        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise DuplicateEmailError(
                "An account with this email address already exists."
            ) from None
'''
    block=replace(block,old,'        db.commit()\n')
    block='        try:\n'+textwrap.indent(block,'    ')+'''        except IntegrityError as exc:
            db.rollback()
            args=getattr(exc.orig,'args',())
            import re
            duplicate=(len(args)>1 and args[0]==1062 and isinstance(args[1],str)
                and re.search(r"for key ['`](?:users\\.)?uq_users_email['`]\\s*$",args[1],re.I))
            if not duplicate:raise
            raise DuplicateEmailError("An account with this email address already exists.") from None

'''
    result[path]=source[:start]+block+source[end:]
    path='app/services/email_service.py';source=(ROOT/path).read_text(encoding='utf-8')
    start=source.index('            verification_url = cls.build_verification_url(verification_token)')
    end=source.index('        if mode != "smtp":',start)
    source=source[:start]+'''            try:
                from ops.local_console import store_verification
                store_verification(recipient_email=recipient_email,verification_token=verification_token,
                    expires_in_minutes=expires_in_minutes)
            except Exception:
                raise EmailDeliveryError("Protected local verification delivery failed.") from None
            return

'''+source[end:]
    result[path]=source
    path='app/schemas/auth.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace(source,'    verification_email_sent: bool','    verification_email_sent: bool\n    delivery_mode: str = "smtp"')
    result[path]=source
    path='app/api/v1/auth.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace(source,'        verification_email_sent=result.verification_email_sent,','        verification_email_sent=result.verification_email_sent,\n        delivery_mode=settings.EMAIL_DELIVERY_MODE,')
    result[path]=source
    for name,value in result.items():compile(value,name,'exec')
    return result


@contextmanager
def load_overlay():
    overlay=Overlay(sources())
    if any(name in sys.modules for name in overlay.sources):raise RuntimeError('Fresh activation process required.')
    sys.meta_path.insert(0,overlay)
    try:yield
    finally:sys.meta_path.remove(overlay)


def main():
    backend=sources();ui=ROOT.parent/'src/AuthPages.jsx';front=ui.read_text(encoding='utf-8')
    front=replace(front,'sent:result.verification_email_sent','sent:result.verification_email_sent,deliveryMode:result.delivery_mode')
    front=replace(front,"location.state?.sent?'Your account was created. Check your university inbox and open the latest verification link.'",
        "location.state?.sent?(location.state?.deliveryMode==='console'?'Your account was created. Ask the local demo operator for your verification link. External email is disabled.':'Your account was created. Check your university inbox and open the latest verification link.')")
    payload={'backend':backend,'frontend':{'src/AuthPages.jsx':front}}
    entries={}
    for name,value in backend.items():
        p=ROOT/name
        entries[name]={'before':hashlib.sha256(p.read_text(encoding='utf-8').encode()).hexdigest() if p.exists() else None,'after':hashlib.sha256(value.encode()).hexdigest()}
    entries['../src/AuthPages.jsx']={'before':hashlib.sha256(ui.read_text(encoding='utf-8').encode()).hexdigest(),'after':hashlib.sha256(front.encode()).hexdigest()}
    (ROOT/'ops/local-activation.bundle.json').write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')
    helpers=('ops/local_console.py','ops/activate_local_policy.py','ops/serve_local_api.py','ops/run_local_stack.py',
        '../start-local.mjs','../stop-local.mjs','../open-local-verification.mjs','../package.json')
    runtime={name:hashlib.sha256((ROOT/name).read_text(encoding='utf-8').encode()).hexdigest() for name in helpers}
    MANIFEST.write_text(json.dumps(dict(status='PREPARED',changes=entries,runtime_files=runtime),indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'backend_files':len(backend),'frontend_files':1,'applied':False}))


if __name__=='__main__':main()
