"""Review-only waiver correction; transforms prospective source, never live files."""
HELPERS='''
from collections import deque
import logging
import re
from sqlalchemy.exc import DBAPIError, IntegrityError

_waiver_diagnostics = deque(maxlen=32)


def waiver_diagnostics():
    return list(_waiver_diagnostics)


def record_waiver_database_error(operation, exc):
    # Never format exceptions, SQL, parameters, driver messages or user values.
    args = getattr(exc.orig, 'args', ())
    code = args[0] if args and type(args[0]) is int and 1000 <= args[0] <= 9999 else None
    row = dict(operation=operation if operation in ('request', 'review') else 'unknown',
               exception_type='IntegrityError' if isinstance(exc, IntegrityError) else 'DBAPIError', mysql_code=code)
    _waiver_diagnostics.append(row)
    logging.getLogger(__name__).warning('waiver_database_error operation=%s type=%s mysql_code=%s',
        row['operation'], row['exception_type'], code)


def duplicate_waiver_constraint(exc):
    args = getattr(exc.orig, 'args', ())
    if not isinstance(exc, IntegrityError) or len(args) < 2 or type(args[0]) is not int or args[0] != 1062:
        return False
    # MySQL's existing unnamed UNIQUE(penalty_id) is named penalty_id.
    # Inspect the key suffix only in memory; never log the driver message.
    if not isinstance(args[1], str):
        return False
    match = re.search(r"for key ['`]([^'`]+)['`]\\s*$", args[1], re.I)
    return bool(match and match[1] in ('penalty_id', 'penalty_waivers.penalty_id'))

'''


def corrected_source(source):
    from ops.prepare_sports_patch import replace
    source=replace(source,'class RestrictionService:',HELPERS+'\nclass RestrictionService:')
    source=replace(source,'    def request_waiver(self,*,actor_id,penalty_id,reason):\n        self.require_activation()\n        try:',
        '    def request_waiver(self,*,actor_id,penalty_id,reason):\n        self.require_activation()\n        try:\n            self.db.rollback()  # Discard authentication snapshot before command locks.')
    source=replace(source,'previous=self.db.scalar(select(PenaltyWaiver).where(PenaltyWaiver.penalty_id==penalty.id))',
        'previous=self.db.scalar(select(PenaltyWaiver).where(PenaltyWaiver.penalty_id==penalty.id).with_for_update().execution_options(populate_existing=True))')
    source=replace(source,'    def review_waiver(self,*,actor_id,waiver_id,approve,reason):\n        self.require_activation()\n        try:',
        '    def review_waiver(self,*,actor_id,waiver_id,approve,reason):\n        self.require_activation()\n        try:\n            self.db.rollback()  # Discard authentication snapshot before discovering lock targets.')
    source=replace(source,'if waiver.status!="PENDING":',
        'if waiver is None or waiver.requested_by!=target: raise WaiverConflict("Waiver unavailable.")\n            if waiver.status!="PENDING":')
    start=source.index('    def request_waiver(');end=source.index('    @staticmethod',start)
    block=source[start:end]
    old='        except Exception:\n            self.db.rollback();raise'
    request='''        except DBAPIError as exc:
            self.db.rollback()
            record_waiver_database_error('request', exc)
            if duplicate_waiver_constraint(exc):
                raise WaiverConflict("A waiver was already requested for this penalty.") from None
            raise
'''+old
    review='''        except DBAPIError as exc:
            self.db.rollback()
            record_waiver_database_error('review', exc)
            raise
'''+old
    if block.count(old)!=2:raise RuntimeError('Waiver handlers drifted.')
    first,second=block.split('    def review_waiver(',1)
    source=source[:start]+replace(first,old,request)+'    def review_waiver('+replace(second,old,review)+source[end:]
    return source
