"""Bounded whole-operation retry after a rolled-back MySQL lock failure.

Claim operations must re-read authorization, eligibility, deadlines and capacity
on every attempt. Never retry only the failed SQL statement or a commit whose
outcome is unknown. Other database failures and business conflicts propagate.
"""
from functools import wraps
import time

from sqlalchemy.exc import OperationalError

from app.services.game_service import GameLockUnavailableError

MAX_LOCK_ATTEMPTS = 3


def retry_mysql_claim(operation):
    @wraps(operation)
    def run(self, *args, **kwargs):
        for attempt in range(MAX_LOCK_ATTEMPTS):
            try:
                return operation(self, *args, **kwargs)
            except GameLockUnavailableError as exc:
                cause = exc.__cause__
                driver_args = getattr(getattr(cause, "orig", None), "args", ())
                if not isinstance(cause, OperationalError) or not driver_args or driver_args[0] not in (1205, 1213):
                    raise
                # The operation has already rolled back; clear transaction state
                # before restarting its entire lock/revalidation protocol.
                self.db.rollback()
                if attempt + 1 == MAX_LOCK_ATTEMPTS:
                    raise
                time.sleep(0.01 * (attempt + 1))
    return run
