"""Actual localhost inspection HTTP checks. Passwords/JWTs stay in memory.

--public never logs in. --staff uses hidden local input for existing staff only.
No verification, role/settings writes, migrations, worker or email operations.
"""
import argparse
import getpass
import json
import logging
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
TARGET='http://127.0.0.1:8000'
RESULT=ROOT/'docs/inspection-live-smoke-result.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--public',action='store_true');mode.add_argument('--staff',action='store_true')
    args=parser.parse_args()
    import httpx
    report=dict(transport='ACTUAL_LOCALHOST_HTTP',public_checks=[],staff_checks=[],
        database_writes=0,workers_started=False,external_emails=0,passwords_saved=False,jwts_saved=False)
    if args.staff and RESULT.exists():report=json.loads(RESULT.read_text(encoding='utf-8'))
    def save():RESULT.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    with httpx.Client(base_url=TARGET,trust_env=False,timeout=15,follow_redirects=False) as client:
        if args.public:
            for path in ('/','/health','/health/db'):
                response=client.get(path);assert response.status_code==200
                report['public_checks'].append(dict(path=path,status=200))
            for path in ('/auth/me','/admin/capabilities','/admin/users','/admin/settings','/admin/audit'):
                response=client.get('/api/v1'+path);assert response.status_code==401
                report['public_checks'].append(dict(path=path,status=401))
            for method,path in (('POST','/auth/register'),('POST','/games'),('POST','/auth/verify-email'),
                ('POST','/auth/resend-verification'),('PUT','/admin/settings'),
                ('GET','/games/slots'),('GET','/restrictions/me')):
                response=client.request(method,'/api/v1'+path,json={} if method!='GET' else None)
                assert response.status_code==503
                report['public_checks'].append(dict(path=path,method=method,status=503))
            report['public_status']='PASSED';report['staff_status']='PENDING_LOCAL_PASSWORD_ENTRY';save()
        else:
            if not __import__('sys').stdin.isatty():raise RuntimeError('Hidden local terminal required.')
            from app.core.security import decode_access_token
            for role,email in (('ADMINISTRATOR','unisport.admin@kletech.ac.in'),
                               ('SPORTS_COORDINATOR','unisport.coordinator@kletech.ac.in')):
                password=token=response=None
                try:
                    password=getpass.getpass(role+' existing password (hidden): ')
                    response=client.post('/api/v1/auth/login',json=dict(email=email,password=password))
                    password=None
                    if response.status_code!=200:
                        report['staff_status']='STOPPED';report['failed_role']=role
                        report['login_status']=response.status_code;save()
                        print(json.dumps(dict(status='STOPPED',role=role,http_status=response.status_code)))
                        return 1
                    body=response.json();token=body['access_token'];response=None
                    claims=decode_access_token(token)
                    assert claims['role']==role and claims['sub']==body['user']['id']
                    headers={'Authorization':'Bearer '+token}
                    profile=client.get('/api/v1/auth/me',headers=headers)
                    assert profile.status_code==200 and profile.json()==body['user']
                    checks=[]
                    for path in ('/admin/capabilities','/admin/users','/admin/settings','/admin/audit'):
                        response=client.get('/api/v1'+path,headers=headers)
                        assert response.status_code==(200 if role=='ADMINISTRATOR' else 403)
                        if role=='ADMINISTRATOR' and path=='/admin/capabilities':
                            caps=response.json()
                            assert caps['settings_read'] and caps['audit_read']
                            assert all(caps[k] is False for k in ('configuration','user_management','administrative_audit'))
                        if role=='ADMINISTRATOR' and path=='/admin/settings':
                            settings=response.json()
                            assert not settings['registration_enabled'] and not settings['lobby_creation_enabled']
                        checks.append(dict(path=path,status=response.status_code))
                    for path in ('/sports','/games','/notifications'):
                        assert client.get('/api/v1'+path,headers=headers).status_code==200
                    report['staff_checks'].append(dict(role=role,login=200,profile=200,jwt_valid=True,checks=checks))
                    save()
                finally:password=token=response=profile=body=headers=None
            report['staff_status']='PASSED';save()
    print(json.dumps(dict(public_status=report.get('public_status'),staff_status=report.get('staff_status'),
                         passwords_saved=False,jwts_saved=False,database_writes=0)))
    return 0


if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps(dict(smoke_stopped=True,details_redacted=True,database_writes=0)))
        raise SystemExit(1) from None
