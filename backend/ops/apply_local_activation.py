"""Apply the exact accepted local activation bundle; never writes a database."""
import hashlib,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    from ops.initialize_staff_catalog import protect_private_parent,private_path
    bundle=json.loads((ROOT/'ops/local-activation.bundle.json').read_text())
    manifest=json.loads((ROOT/'ops/local-activation.manifest.json').read_text())
    result=json.loads((ROOT/'docs/local-activation-acceptance-result.json').read_text())
    expected=hashlib.sha256(json.dumps(bundle['backend'],sort_keys=True).encode()).hexdigest()
    if (result['tests_run']!=35 or result['failures'] or result['errors'] or result['skips'] or
        not result['baseline_restored'] or result['prospective_source_sha256']!=expected):
        raise RuntimeError('Exact candidate has not passed acceptance.')
    targets={**{name:ROOT/name for name in bundle['backend']},**{'../'+name:ROOT.parent/name for name in bundle['frontend']}}
    values={**bundle['backend'],**{'../'+name:value for name,value in bundle['frontend'].items()}}
    originals={}
    for name,path in targets.items():
        path.resolve().relative_to(ROOT.parent.resolve())
        original=path.read_text(encoding='utf-8') if path.exists() else None
        digest=hashlib.sha256(original.encode()).hexdigest() if original is not None else None
        if digest!=manifest['changes'][name]['before']:raise RuntimeError('Activation baseline drifted.')
        if hashlib.sha256(values[name].encode()).hexdigest()!=manifest['changes'][name]['after']:raise RuntimeError('Candidate source mismatch.')
        originals[name]=original
    protect_private_parent();backup=private_path(ROOT/'.local-ops/setup/local-activation-source-backup.json')
    if backup.exists():raise RuntimeError('Existing rollback receipt requires review.')
    backup.write_text(json.dumps(originals),encoding='utf-8')
    changed=[]
    try:
        for name,path in targets.items():
            path.write_text(values[name],encoding='utf-8');changed.append(name)
        for name,path in targets.items():
            if hashlib.sha256(path.read_text(encoding='utf-8').encode()).hexdigest()!=manifest['changes'][name]['after']:
                raise RuntimeError('Applied source mismatch.')
    except Exception:
        for name in reversed(changed):
            if originals[name] is None:targets[name].unlink(missing_ok=True)
            else:targets[name].write_text(originals[name],encoding='utf-8')
        raise
    report=dict(status='SOURCE_APPLIED',files=len(targets),prospective_source_sha256=expected,
        policies_changed=False,database_writes=0,migrations=0,external_emails=0)
    (ROOT/'docs/local-activation-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(json.dumps({'activation_stopped':True,'error_type':type(exc).__name__,'details_redacted':True}))
        raise SystemExit(1) from None
