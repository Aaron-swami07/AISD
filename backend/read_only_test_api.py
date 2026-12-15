"""Local read-only frontend preview on unisport_ai_test; no setup or migrations."""
import os
import re
from pathlib import Path

from dotenv import load_dotenv


def main():
    load_dotenv(Path(__file__).parent / '.env', override=False)
    if os.getenv('TEST_DB_NAME') != 'unisport_ai_test':
        raise SystemExit('TEST_DB_NAME must be unisport_ai_test; no application fallback is allowed.')
    for key in ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD'):
        value = os.getenv('TEST_DB_' + key)
        if not value:
            raise SystemExit('Dedicated TEST_DB settings are incomplete.')
        os.environ['DB_' + key] = value
    os.environ['DEBUG'] = 'false'
    import smtplib
    def blocked_email(*args, **kwargs):
        raise RuntimeError('Email delivery is forbidden in the read-only test preview.')
    smtplib.SMTP = smtplib.SMTP_SSL = blocked_email
    from sqlalchemy import event, text
    from app.db.session import engine
    from app.main import create_app
    from fastapi.responses import JSONResponse
    import uvicorn

    if engine.url.database != 'unisport_ai_test':
        raise SystemExit('Refusing a non-test engine.')

    @event.listens_for(engine, 'before_cursor_execute')
    def reject_writes(connection, cursor, statement, parameters, context, executemany):
        if not statement.lstrip().upper().startswith(('SELECT ', 'SHOW ', 'DESCRIBE ', 'EXPLAIN ')):
            raise RuntimeError('Database writes are forbidden in read-only preview.')

    with engine.connect() as db:
        if db.scalar(text('SELECT DATABASE()')) != 'unisport_ai_test':
            raise SystemExit('Database target mismatch.')
        if db.scalar(text('SELECT version_num FROM alembic_version')) != 'f80801000001':
            raise SystemExit('Unexpected test schema revision. No migrations were run.')
    application = create_app()

    @application.middleware('http')
    async def read_only_routes(request, call_next):
        path = request.url.path
        allowed = request.method == 'GET' and (
            path in ('/api/v1/students/me/schedule', '/api/v1/students/me/waitlist')
            or
            path in ('/api/v1/auth/me', '/api/v1/sports', '/api/v1/games', '/api/v1/notifications', '/api/v1/penalty-waivers', '/api/v1/no-show-reports/me', '/api/v1/coordinator/no-show-reports', '/api/v1/admin/capabilities', '/api/v1/admin/users', '/api/v1/admin/analytics', '/api/v1/admin/settings', '/api/v1/admin/audit')
            or re.fullmatch(r'/api/v1/games/[0-9a-fA-F-]{36}(?:/ownership|/waitlist/me|/attendance(?:/me)?)?', path)
            or re.fullmatch(r'/api/v1/no-show-reports/[0-9a-fA-F-]{36}', path)
            or re.fullmatch(r'/api/v1/games/[0-9a-fA-F-]{36}/witness-opportunities', path)
            or re.fullmatch(r'/api/v1/no-show-reports/[0-9a-fA-F-]{36}/witness-eligibility', path)
        )
        # Login reads existing credentials; registration/resend/verification are blocked.
        allowed = allowed or (request.method == 'POST' and path == '/api/v1/auth/login')
        if not allowed:
            return JSONResponse(status_code=403, content={'detail': 'This test preview permits only login and approved read endpoints.'})
        return await call_next(request)

    print('Read-only test API: unisport_ai_test on 127.0.0.1:8001; writes and email actions blocked.')
    uvicorn.run(application, host='127.0.0.1', port=8001, access_log=False)


if __name__ == '__main__':
    main()
