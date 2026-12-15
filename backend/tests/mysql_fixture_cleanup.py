"""UUID-scoped child cleanup for existing MySQL acceptance fixtures.

No writes occur on import. These functions run only inside approved fixture
teardown, before parent game/user records are removed.
"""
from sqlalchemy import select,delete
from app.models.notifications import Notification,NotificationDelivery
from app.models.restrictions import PenaltyWaiver,RestrictionEvent,RestrictionState


def cleanup_user_children(db,user_ids):
    user_ids=tuple(user_ids)
    if not user_ids:raise ValueError("Fixture user scope is required.")
    notices=select(Notification.id).where(Notification.user_id.in_(user_ids))
    db.execute(delete(NotificationDelivery).where(NotificationDelivery.notification_id.in_(notices)))
    db.execute(delete(Notification).where(Notification.user_id.in_(user_ids)))
    db.execute(delete(PenaltyWaiver).where(PenaltyWaiver.requested_by.in_(user_ids)))
    db.execute(delete(RestrictionEvent).where(RestrictionEvent.user_id.in_(user_ids)))
    db.execute(delete(RestrictionState).where(RestrictionState.user_id.in_(user_ids)))
