"""Read-only personal schedule/waitlist; never invokes lifecycle maintenance."""
import base64
import binascii
import json
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, exists, func, or_, select

from app.models.enums import GameStatus, ParticipantStatus
from app.models.game import Game, GameParticipant
from app.models.sport import GameFormat, Sport
from app.models.waitlist import WaitlistEntry, WaitlistOffer
from app.schemas.student_commitments import StudentGame, StudentSchedule, StudentWaitlist, StudentWaitlistEntry
from app.utils.datetime import from_db_utc, to_utc, utc_now


class InvalidStudentCursor(Exception):
    pass


def decode_cursor(cursor, kind):
    if cursor is None:
        return None
    try:
        if not cursor or len(cursor) > 1024:
            raise ValueError
        payload = json.loads(base64.b64decode(cursor + '=' * (-len(cursor) % 4), altchars=b'-_', validate=True))
        if not isinstance(payload, dict) or set(payload) != {'kind', 'start', 'id'} or payload['kind'] != kind:
            raise ValueError
        if not isinstance(payload['start'], str) or not isinstance(payload['id'], str):
            raise ValueError
        start = datetime.fromisoformat(payload['start'])
        if start.tzinfo is None or start.utcoffset() is None:
            raise ValueError
        return to_utc(start), str(UUID(payload['id']))
    except (ValueError, TypeError, KeyError, binascii.Error) as exc:
        raise InvalidStudentCursor('Invalid personal results cursor.') from exc


def encode_cursor(row, kind):
    payload = dict(kind=kind, start=to_utc(row['scheduled_start_at']).isoformat(), id=row['game_id'])
    return base64.urlsafe_b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode().rstrip('=')


def project_game(row, actor_id):
    return StudentGame(id=row['game_id'], sport=dict(id=row['sport_id'], name=row['sport_name'], category=row['category']),
        game_format=dict(id=row['format_id'], name=row['format_name']),
        scheduled_start_at=to_utc(row['scheduled_start_at']),
        actual_end_at=to_utc(row['actual_end_at']) if row['actual_end_at'] is not None else None,
        status=row['game_status'], confirmed_player_count=int(row['confirmed_count']),
        target_player_count=row['target_player_count'], is_owner=row['owner_id'] == actor_id)


def project_offer(row, now):
    if row['entry_offer_id'] is None:
        return 'NONE', None
    if row['offer_id'] is None:
        return 'UNAVAILABLE', None
    opened, expires = to_utc(row['opened_at']), to_utc(row['expires_at'])
    if row['offer_status'] == 'EXPIRED' or (row['offer_status'] == 'OPEN' and now >= min(expires, to_utc(row['scheduled_start_at']), opened+timedelta(minutes=10))):
        return 'EXPIRED', None
    # Expose only a currently open, correctly bounded offer for this very game.
    # Do not manufacture a new deadline or turn a read into a seat reservation.
    if row['offer_status'] == 'OPEN' and opened <= now < expires <= min(to_utc(row['scheduled_start_at']), opened+timedelta(minutes=10)):
        return 'OPEN', dict(id=row['offer_id'], expires_at=expires)
    return 'UNAVAILABLE', None


class StudentCommitmentsService:
    def __init__(self, db):
        self.db = db

    def now(self):
        return from_db_utc(self.db.scalar(select(func.utc_timestamp(6)))) if self.db.get_bind().dialect.name == 'mysql' else utc_now()

    def statement(self, actor_id, kind, now):
        count = select(func.count(GameParticipant.id)).where(GameParticipant.game_id == Game.id,
            GameParticipant.status == ParticipantStatus.CONFIRMED).correlate(Game).scalar_subquery()
        query = select(Game.id.label('game_id'), Game.scheduled_start_at, Game.actual_end_at,
            Game.status.label('game_status'), Game.target_player_count, count.label('confirmed_count'),
            func.coalesce(Game.current_owner_id, Game.creator_id).label('owner_id'),
            GameFormat.id.label('format_id'), GameFormat.name.label('format_name'),
            Sport.id.label('sport_id'), Sport.name.label('sport_name'), Sport.category).select_from(Game).join(
                GameFormat, Game.game_format_id == GameFormat.id).join(Sport, GameFormat.sport_id == Sport.id)
        if kind == 'schedule':
            return query.where(Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
                exists(select(GameParticipant.id).where(GameParticipant.game_id == Game.id,
                    GameParticipant.user_id == actor_id, GameParticipant.status == ParticipantStatus.CONFIRMED)))
        return query.join(WaitlistEntry, WaitlistEntry.game_id == Game.id).outerjoin(WaitlistOffer,
            and_(WaitlistOffer.id == WaitlistEntry.offer_id, WaitlistOffer.game_id == Game.id)).add_columns(
                WaitlistEntry.id.label('entry_id'), WaitlistEntry.joined_at,
                WaitlistEntry.offer_id.label('entry_offer_id'), WaitlistOffer.id.label('offer_id'),
                WaitlistOffer.status.label('offer_status'), WaitlistOffer.opened_at, WaitlistOffer.expires_at).where(
                    WaitlistEntry.user_id == actor_id, WaitlistEntry.status == 'WAITING',
                    Game.status == GameStatus.CONFIRMED, Game.scheduled_start_at > now)

    def page(self, actor_id, kind, *, limit=10, cursor=None):
        if kind not in ('schedule', 'waitlist') or not 1 <= limit <= 50:
            raise InvalidStudentCursor('Invalid personal results request.')
        after = decode_cursor(cursor, kind)  # Reject malformed cursors before SQL.
        # Suppress autoflush even if a future caller provides a dirty Session.
        # Reads neither acquire FOR UPDATE locks nor commit pending changes.
        with self.db.no_autoflush:
            now = self.now()
            query = self.statement(str(actor_id), kind, now)
            total = self.db.scalar(select(func.count()).select_from(query.with_only_columns(Game.id).subquery()))
            if after:
                start, ident = after
                query = query.where(or_(Game.scheduled_start_at > start,
                    and_(Game.scheduled_start_at == start, Game.id > ident)))
            rows = list(self.db.execute(query.order_by(Game.scheduled_start_at, Game.id).limit(limit+1)).mappings())
        next_cursor = encode_cursor(rows[limit-1], kind) if len(rows) > limit else None
        common = dict(total=int(total), next_cursor=next_cursor, server_time=now)
        if kind == 'schedule':
            return StudentSchedule(items=[project_game(row, str(actor_id)) for row in rows[:limit]], **common)
        items = []
        for row in rows[:limit]:
            state, offer = project_offer(row, now)
            items.append(StudentWaitlistEntry(id=row['entry_id'], game=project_game(row, str(actor_id)),
                joined_at=to_utc(row['joined_at']), offer_state=state, offer=offer))
        return StudentWaitlist(items=items, **common)
