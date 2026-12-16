"""Small, explicit local demo seed through normal verified-student HTTP flows.

Default is plan-only. --apply retains three synthetic accounts and three lobbies;
it never updates existing users, policy, catalog, schema or historical games.
Private receipts allow repeat runs to read back the same fixtures without duplicates.
An ambiguous mutation stops for review rather than automatically retrying.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import urllib.error
import urllib.request
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:5173/api/v1/'
CHOICES = (('Badminton', 'Doubles'), ('Basketball', '3v3'), ('Football', '5-a-side (campus)'))


class ApiFailure(Exception):
    def __init__(self, stage, status):
        self.stage, self.status = stage, status


def api(path, *, body=None, token=None, expected=200):
    headers = {'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if body is not None:
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
    # Redirects are not followed: passwords/tokens must stay on this loopback origin.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *_args, **_kwargs):
            return None
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=20) as response:
            if response.status != expected:
                raise ApiFailure(path.split('/')[0], response.status)
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise ApiFailure(path.split('/')[0], exc.code) from None


def write_receipt(path, value):
    temporary = path.with_name('demo-pending-' + uuid4().hex + '.json')
    try:
        with temporary.open('x', encoding='utf-8') as output:
            json.dump(value, output, indent=2)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def mutate(path, receipt, operation, action):
    if receipt.get('pending'):
        raise RuntimeError('An earlier ambiguous request needs read-only review.')
    receipt['pending'] = operation
    write_receipt(path, receipt)
    result = action()
    return result  # Caller saves its result before clearing pending.


def save(path, receipt):
    receipt['pending'] = None
    write_receipt(path, receipt)


def publish(receipt):
    path = ROOT.parent / 'src/demo-lobbies.json'
    existing = json.loads(path.read_text(encoding='utf-8'))
    ids = list(dict.fromkeys([*existing['ids'], *(item['id'] for item in receipt['games'])]))
    path.write_text(json.dumps({'ids': ids}, indent=2) + '\n', encoding='utf-8')


def preflight():
    from sqlalchemy import create_engine, text
    from app.core.config import settings
    from app.db.session import DATABASE_URL
    from app.worker import verify_worker_schema
    from ops.run_local_stack import healthy_status
    if settings.DB_NAME != 'unisport_ai' or settings.APP_ENV.lower() not in ('local', 'dev', 'development') or settings.EMAIL_DELIVERY_MODE != 'console':
        raise RuntimeError('Local console application configuration required.')
    if 'kletech.ac.in' not in settings.UNIVERSITY_EMAIL_DOMAINS:
        raise RuntimeError('Approved demo university domain is not configured.')
    healthy_status()
    engine = create_engine(DATABASE_URL, hide_parameters=True, connect_args={'connect_timeout':5, 'init_command':'SET SESSION TRANSACTION READ ONLY'})
    try:
        with engine.connect() as db:
            verify_worker_schema(db)
            if db.scalar(text('SELECT DATABASE()')) != 'unisport_ai':
                raise RuntimeError('Application target mismatch.')
            policy = db.execute(text('SELECT registration_enabled,lobby_creation_enabled FROM university_settings WHERE id=1')).one()
            if not all(policy):
                raise RuntimeError('Both existing policy switches must already be active.')
            db.rollback()
    finally:
        engine.dispose()


def seed():
    preflight()
    from ops.local_console import private_directory, read_local_token
    from ops.initialize_staff_catalog import private_path
    import msvcrt
    directory = private_directory()
    lock = (directory / 'demo-lobbies.lock').open('a+b')
    try:
        lock.write(b'0'); lock.flush(); lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        path = private_path(directory / 'demo-lobbies-receipt.json')
        if path.exists():
            receipt = json.loads(path.read_text(encoding='utf-8'))
            if receipt.get('target') != 'unisport_ai' or receipt.get('version') != 1 or len(receipt.get('accounts', [])) != 3 or receipt.get('pending'):
                raise RuntimeError('Existing receipt requires review; no mutation retried.')
        else:
            batch = uuid4().hex
            receipt = {'version':1, 'target':'unisport_ai', 'batch':batch, 'accounts':[
                {'name':f'Demo Sports Host {i+1}', 'email':f'unisport.demo.{batch[:12]}.{i+1}@kletech.ac.in', 'password':'Demo9!' + secrets.token_urlsafe(26), 'id':None, 'verified':False}
                for i in range(3)], 'games':[], 'join_verified':False, 'pending':None}
            write_receipt(path, receipt)
        tokens = []
        writes = {'accounts_created':0, 'accounts_verified':0, 'lobbies_created':0, 'joins':0}
        for index, account in enumerate(receipt['accounts']):
            if not account['id']:
                result = mutate(path, receipt, f'register_demo_{index+1}', lambda:api('auth/register', body={'full_name':account['name'], 'email':account['email'], 'password':account['password']}, expected=201))
                account['id'] = result['user']['id']
                writes['accounts_created'] += 1
                save(path, receipt)
                if not result['verification_email_sent'] or result['delivery_mode'] != 'console':
                    raise RuntimeError('Console delivery was not successful.')
            if not account['verified']:
                result = mutate(path, receipt, f'verify_demo_{index+1}', lambda:api('auth/verify-email', body={'token':read_local_token(account['email'])}))
                if result['user']['id'] != account['id']:
                    raise RuntimeError('Verified account identity mismatch.')
                account['verified'] = True
                writes['accounts_verified'] += 1
                save(path, receipt)
            login = api('auth/login', body={'email':account['email'], 'password':account['password']})
            token = login['access_token']
            profile = api('auth/me', token=token)
            if profile['id'] != account['id'] or profile['role'] != 'STUDENT' or not profile['is_active'] or not profile['is_email_verified']:
                raise RuntimeError('Expected an active verified synthetic Student.')
            tokens.append(token)
        catalog = api('sports', token=tokens[0])
        # Explicit timetable refresh uses the same guarded endpoint as the UI.
        slots = api('games/slots', token=tokens[0])['items'] if len(receipt['games']) < 3 else []
        earliest = (datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Kolkata')) + timedelta(days=2)).date().isoformat()
        available = sorted((slot for slot in slots if slot['status']=='AVAILABLE' and slot['campus_date']>=earliest), key=lambda slot:(slot['campus_date'],slot['start_time'],slot['id']))
        remaining = 3 - len(receipt['games'])
        if len(available) < remaining:
            raise RuntimeError('Not enough future campus slots; no existing reservation was changed.')
        for index in range(len(receipt['games']), 3):
            sport_name, format_name = CHOICES[index]
            sport = next(sport for sport in catalog if sport['name']==sport_name)
            fmt = next(fmt for fmt in sport['game_formats'] if fmt['name']==format_name)
            slot = available.pop(0)
            result = mutate(path, receipt, f'create_demo_lobby_{index+1}', lambda:api('games', token=tokens[index], body={'game_format_id':fmt['id'], 'starting_slot_id':slot['id'], 'extension_minutes':0, 'target_player_count':fmt['min_players']}, expected=201))
            receipt['games'].append({'id':result['id'], 'sport':sport_name, 'format':format_name, 'host_index':index, 'starting_slot_id':slot['id']})
            writes['lobbies_created'] += 1
            save(path, receipt)
            publish(receipt)
        # A different synthetic host actually joins through Vite -> API -> MySQL.
        if not receipt['join_verified']:
            game = receipt['games'][0]
            result = mutate(path, receipt, 'join_demo_lobby', lambda:api('games/' + game['id'] + '/participants', token=tokens[2], body={}))
            if result['id'] != game['id'] or result['confirmed_player_count'] < 2:
                raise RuntimeError('Join readback mismatch.')
            receipt['join_verified'] = True
            writes['joins'] += 1
            save(path, receipt)
        publish(receipt)
        result = []
        for game in receipt['games']:
            current = api('games/' + game['id'], token=tokens[2])
            result.append({key:current[key] for key in ('id','scheduled_start_at','status','confirmed_player_count','target_player_count')})
            if current['status'] != 'CONFIRMED' or current['confirmed_player_count'] >= current['target_player_count']:
                raise RuntimeError('Demo has aged or filled; preserve its history and review before another seed.')
        return {'status':'READY','demo_accounts':3,'demo_lobbies':result,'writes_this_run':writes,'create_acceptance':'PASSED','join_acceptance':'PASSED','external_emails':0,'schema_changes':0}
    finally:
        lock.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps({'status':'PLAN_ONLY','accounts':3,'lobbies':3,'database_writes':0,'sports':[name for name,_ in CHOICES]}))
    else:
        try:
            print(json.dumps(seed()))
        except ApiFailure as exc:
            print(json.dumps({'status':'STOPPED_FOR_REVIEW','api_stage':exc.stage,'http_status':exc.status,'details_redacted':True})); raise SystemExit(1) from None
        except Exception as exc:
            print(json.dumps({'status':'STOPPED_FOR_REVIEW','error_type':type(exc).__name__,'details_redacted':True})); raise SystemExit(1) from None
