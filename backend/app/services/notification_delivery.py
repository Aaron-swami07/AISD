"""Lease delivery in short transactions; perform SMTP outside database locks."""
import logging
import smtplib
from email.message import EmailMessage
from uuid import uuid4
from datetime import timedelta
from sqlalchemy import select,or_,and_
from app.models.notifications import Notification,NotificationDelivery
from app.models.user import User
from app.services.lifecycle import database_now
from app.services.notifications import actionable
from app.services.delivery_policy import retry_at,email_message_id,MAX_DELIVERY_ATTEMPTS

logger=logging.getLogger(__name__)


class DeliveryService:
    def __init__(self,factory,*,lease_seconds=120):
        self.factory=factory;self.lease_seconds=lease_seconds

    def claim(self):
        with self.factory() as db:
            now=database_now(db)
            row=db.scalar(select(NotificationDelivery).where(or_(
                and_(NotificationDelivery.status=="PENDING",NotificationDelivery.next_attempt_at<=now),
                and_(NotificationDelivery.status=="IN_FLIGHT",NotificationDelivery.lease_until<=now),
            )).order_by(NotificationDelivery.next_attempt_at,NotificationDelivery.id).limit(1).with_for_update(skip_locked=True))
            if row is None:return None
            if row.attempt_count>=MAX_DELIVERY_ATTEMPTS:
                row.status="DEAD";row.failure_category="LEASE_EXHAUSTED";row.lease_token=None;row.lease_until=None
                db.commit();return None
            row.status="IN_FLIGHT";row.attempt_count+=1;row.lease_token=str(uuid4());row.lease_until=now+timedelta(seconds=self.lease_seconds)
            result=(row.id,row.lease_token,row.notification_id,row.attempt_count)
            db.commit();return result

    def finish(self,ident,token,*,failure=None,transient=False):
        with self.factory() as db:
            now=database_now(db)
            row=db.scalar(select(NotificationDelivery).where(NotificationDelivery.id==ident,
                NotificationDelivery.status=="IN_FLIGHT",NotificationDelivery.lease_token==token,
                NotificationDelivery.lease_until>now).with_for_update())
            if row is None:return False
            row.lease_token=None;row.lease_until=None
            if failure is None:
                row.status="SENT";row.sent_at=now;row.failure_category=None
            else:
                due=retry_at(attempt=row.attempt_count,now=now,transient=transient)
                row.status="PENDING" if due else "DEAD"
                row.next_attempt_at=due or now;row.failure_category=failure
            db.commit();return True

    def deliver_one(self,sender):
        job=self.claim()
        if job is None:return False
        ident,token,notice_id,_=job
        with self.factory() as db:
            now=database_now(db);notice=db.get(Notification,notice_id)
            user=db.get(User,notice.user_id) if notice else None
            if not notice or not user or not user.is_active or not user.is_email_verified or not actionable(db,notice,now):
                payload=None
            else:
                payload=dict(notification_id=notice.id,recipient=user.email,title=notice.title,body=notice.body)
        if payload is None:
            self.finish(ident,token,failure="STALE_OR_INELIGIBLE");return True
        # No database transaction remains open while the transport runs.
        try:
            sender(**payload)
        except smtplib.SMTPResponseException as exc:
            self.finish(ident,token,failure="SMTP_RESPONSE",transient=400<=exc.smtp_code<500)
        except (smtplib.SMTPException,OSError):
            self.finish(ident,token,failure="TRANSPORT_UNAVAILABLE",transient=True)
        except Exception:
            self.finish(ident,token,failure="TRANSPORT_CONFIGURATION")
        else:self.finish(ident,token)
        return True


def console_sender(**payload):
    logger.info("Development console notification id=%s",payload["notification_id"])


def smtp_sender(*,notification_id,recipient,title,body):
    from app.core.config import settings
    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        raise ValueError("SMTP configuration is incomplete.")
    message=EmailMessage();message["Message-ID"]=email_message_id(notification_id)
    message["From"]=settings.SMTP_FROM_EMAIL;message["To"]=recipient;message["Subject"]=title
    message.set_content(body)
    transport=smtplib.SMTP_SSL if settings.SMTP_USE_SSL else smtplib.SMTP
    with transport(settings.SMTP_HOST,settings.SMTP_PORT,timeout=settings.SMTP_TIMEOUT_SECONDS) as smtp:
        if not settings.SMTP_USE_SSL and settings.SMTP_USE_TLS:smtp.starttls()
        if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:smtp.login(settings.SMTP_USERNAME,settings.SMTP_PASSWORD)
        smtp.send_message(message)
