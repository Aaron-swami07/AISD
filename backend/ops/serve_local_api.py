"""Loopback API with a graceful owner-only stack stop marker and redacted output."""
import logging
from pathlib import Path


def main():
    from app.core.config import settings
    if settings.DB_NAME!='unisport_ai' or settings.EMAIL_DELIVERY_MODE!='console' or settings.APP_ENV.lower() not in ('local','dev','development'):
        raise RuntimeError('This launcher requires local console delivery.')
    import smtplib
    def blocked(*_a,**_kw):raise RuntimeError('External emails are disabled for the local demo.')
    smtplib.SMTP=smtplib.SMTP_SSL=blocked
    logging.disable(logging.CRITICAL)
    from app.main import app
    import uvicorn
    stop=Path(__file__).resolve().parents[1]/'.local-ops/setup/local-stack.stop'
    class Server(uvicorn.Server):
        async def on_tick(self,counter):
            if stop.exists():self.should_exit=True
            return await super().on_tick(counter)
    Server(uvicorn.Config(app,host='127.0.0.1',port=8000,access_log=False,log_config=None,log_level='critical')).run()


if __name__=='__main__':
    try:main()
    except Exception:
        print('Local API stopped; review startup prerequisites. Details redacted.',flush=True)
        raise SystemExit(1) from None
