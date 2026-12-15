"""Separate supervised worker. Default is schema inspection, not writes.

Never start with --allow-writes or --send-email without owner authorization.
No schema creation or migrations are performed by this module.
"""
import argparse
import logging
import signal
import os
from pathlib import Path
from datetime import datetime,timezone
from threading import Event

logger=logging.getLogger(__name__)


def verify_worker_schema(connection):
    """Read-only final-schema validation; never migrates or enables API gates."""
    from sqlalchemy import inspect, text
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from app.db.base import Base
    import app.models
    revisions = list(connection.execute(text('SELECT version_num FROM alembic_version')).scalars())
    if revisions != ['f80801000001']:
        raise RuntimeError('Worker requires the approved final schema revision f80801000001.')
    if set(inspect(connection).get_table_names()) != set(Base.metadata.tables) | {'alembic_version'}:
        raise RuntimeError('Worker schema tables do not match the current models.')
    if compare_metadata(MigrationContext.configure(connection, opts={'compare_type': True}), Base.metadata):
        raise RuntimeError('Worker schema does not match the current model definitions.')


def process_game(factory,gid,cutoff):
    """One actual worker unit, also exercised by worker-versus-API tests."""
    from sqlalchemy import select
    from app.models.game import Game,GameParticipant
    from app.models.waitlist import WaitlistEntry
    from app.repositories.user_repository import UserRepository
    from app.services.lifecycle import advance_locked
    with factory() as db:
        owners=db.execute(select(Game.creator_id,Game.current_owner_id).where(Game.id==gid)).first()
        if owners is None:return None
        discovered=set(db.scalars(select(GameParticipant.user_id).where(GameParticipant.game_id==gid)))
        discovered.update(db.scalars(select(WaitlistEntry.user_id).where(WaitlistEntry.game_id==gid)))
        discovered.update(uid for uid in owners if uid)
        db.rollback()
        UserRepository(db).lock_many_by_id(discovered)
        game=db.scalar(select(Game).where(Game.id==gid).with_for_update().execution_options(populate_existing=True))
        if game is None:return None
        current=set(db.scalars(select(GameParticipant.user_id).where(GameParticipant.game_id==gid).with_for_update()))
        current.update(db.scalars(select(WaitlistEntry.user_id).where(WaitlistEntry.game_id==gid).with_for_update()))
        current.update(uid for uid in (game.creator_id,game.current_owner_id) if uid)
        if not current<=discovered:
            raise RuntimeError("Membership changed during lock discovery; retry next scan.")
        plan=advance_locked(db,game,bridge_since=cutoff)
        db.commit()
        return plan


def process_restriction(factory,uid,cutoff):
    from app.repositories.user_repository import UserRepository
    from app.services.lifecycle import database_now
    from app.services.restrictions import RestrictionService
    from app.services.notifications import stage_restriction_events
    with factory() as db:
        UserRepository(db).get_by_id(uid,for_update=True,populate_existing=True)
        now=database_now(db)
        RestrictionService(db).state_locked(uid,now)
        stage_restriction_events(db,uid,cutoff)
        db.commit()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-database",action="store_true",help="Require all separate TEST_DB_* settings")
    parser.add_argument("--allow-writes",action="store_true",help="Start only after explicit approval")
    parser.add_argument("--allow-application-database",action="store_true")
    parser.add_argument("--send-email",action="store_true",help="External SMTP requires separate approval")
    parser.add_argument("--console-delivery",action="store_true",help="Simulation; marks outbox as SENT without SMTP")
    parser.add_argument("--since",help="Approved notification bridge cutoff, timezone-aware ISO timestamp")
    parser.add_argument("--once",action="store_true")
    parser.add_argument("--interval",type=float,default=5)
    parser.add_argument("--batch-size",type=int,default=50)
    parser.add_argument("--stop-file",help="Supervisor-owned stop marker; exits between transaction units")
    args=parser.parse_args()
    if args.interval<1 or not 1<=args.batch_size<=500:parser.error("Interval must be >=1s and batch size 1..500.")
    if args.send_email and args.console_delivery:parser.error("Choose one delivery transport.")
    if args.allow_writes and not args.since:parser.error("An approved --since cutoff is required for writes.")
    cutoff=datetime.fromisoformat(args.since) if args.since else None
    if cutoff and cutoff.utcoffset() is None:parser.error("Cutoff requires a timezone.")
    cutoff=cutoff.astimezone(timezone.utc) if cutoff else None
    from dotenv import dotenv_values
    import os
    from sqlalchemy import create_engine,select,text,inspect
    from sqlalchemy.engine import URL
    from sqlalchemy.orm import sessionmaker
    from app.core.config import settings,BASE_DIR
    from app.db.timezone import configure_mysql_utc_session
    from app.models.game import Game
    from app.models.game import GameParticipant
    from app.models.waitlist import WaitlistEntry
    from app.models.user import User
    from app.models.enums import GameStatus
    from app.models.restrictions import RestrictionState
    from app.services.lifecycle import advance_locked,database_now
    from app.services.slot_service import SlotService
    from app.services.restrictions import RestrictionService
    from app.repositories.user_repository import UserRepository
    from app.services.notifications import stage_restriction_events
    from app.services.notification_delivery import DeliveryService,smtp_sender,console_sender
    if args.test_database:
        config=dotenv_values(BASE_DIR/".env")
        vals={key:os.getenv("TEST_DB_"+key) or config.get("TEST_DB_"+key) for key in ("HOST","PORT","NAME","USER","PASSWORD")}
        if not all(vals.values()) or vals["NAME"]!="unisport_ai_test":parser.error("Explicit unisport_ai_test configuration required.")
    else:
        vals=dict(HOST=settings.DB_HOST,PORT=settings.DB_PORT,NAME=settings.DB_NAME,USER=settings.DB_USER,PASSWORD=settings.DB_PASSWORD)
        if args.allow_writes and not args.allow_application_database:parser.error("Application writes require separate explicit authorization.")
    if args.console_delivery and settings.APP_ENV.lower() not in ("development","dev","local","test"):
        parser.error("Console transport is development-only.")
    if args.send_email and settings.EMAIL_DELIVERY_MODE!="smtp":parser.error("SMTP email delivery must be configured explicitly.")
    engine=create_engine(URL.create("mysql+pymysql",username=vals["USER"],password=vals["PASSWORD"],host=vals["HOST"],port=int(vals["PORT"]),database=vals["NAME"]),echo=False,pool_pre_ping=True)
    configure_mysql_utc_session(engine)
    factory=sessionmaker(bind=engine,autoflush=False)
    with engine.connect() as conn:
        conn.exec_driver_sql("START TRANSACTION READ ONLY")
        try:
            verify_worker_schema(conn)
        except RuntimeError as exc:
            parser.error(str(exc))
        conn.rollback()
    if not args.allow_writes:
        logger.info("Worker schema preflight passed; no write loop started.");engine.dispose();return
    stopped=Event()
    for name in (signal.SIGINT,signal.SIGTERM):signal.signal(name,lambda *_:stopped.set())
    if hasattr(signal,"SIGBREAK"):signal.signal(signal.SIGBREAK,lambda *_:stopped.set())
    def stopping():
        if args.stop_file and Path(args.stop_file).is_file():stopped.set()
        return stopped.is_set()
    sender=smtp_sender if args.send_email else console_sender if args.console_delivery else None
    delivery=DeliveryService(factory,lease_seconds=max(120,settings.SMTP_TIMEOUT_SECONDS+30))
    after_game=None;after_user=None
    logger.info("Worker started pid=%s transport=%s",os.getpid(),"smtp" if args.send_email else "console" if args.console_delivery else "disabled")
    try:
        while not stopping():
            try:
                with factory() as db:
                    SlotService(db).ensure_window(database_now(db));db.commit()
                with factory() as db:
                    # UUID keyset scanning prevents review-blocked rows starving others.
                    query=select(Game.id).order_by(Game.id).limit(args.batch_size)
                    if after_game:query=query.where(Game.id>after_game)
                    game_ids=list(db.scalars(query))
                for gid in game_ids:
                    if stopping():break
                    try:
                        plan=process_game(factory,gid,cutoff)
                        if plan is not None and plan.review_reason:logger.warning("Lifecycle review required game_id=%s",gid)
                    except Exception as exc:logger.warning("Worker game deferred game_id=%s category=%s",gid,type(exc).__name__)
                after_game=game_ids[-1] if len(game_ids)==args.batch_size else None
                with factory() as db:
                    query=select(RestrictionState.user_id).order_by(RestrictionState.user_id).limit(args.batch_size)
                    if after_user:query=query.where(RestrictionState.user_id>after_user)
                    users=list(db.scalars(query))
                for uid in users:
                    if stopping():break
                    try:
                        process_restriction(factory,uid,cutoff)
                    except Exception as exc:logger.warning("Worker restriction deferred category=%s",type(exc).__name__)
                after_user=users[-1] if len(users)==args.batch_size else None
                if sender:
                    for _ in range(args.batch_size):
                        if stopping() or not delivery.deliver_one(sender):break
                logger.info("Worker heartbeat games=%s restriction_users=%s",len(game_ids),len(users))
            except Exception as exc:logger.error("Worker pass failed category=%s",type(exc).__name__)
            if args.once or stopping():break
            stopped.wait(args.interval)
    finally:
        engine.dispose()
        logger.info("Worker stopped cleanly pid=%s",os.getpid())


if __name__=="__main__":
    logging.basicConfig(level=logging.INFO)
    main()
