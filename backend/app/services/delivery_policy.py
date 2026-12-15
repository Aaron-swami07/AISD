"""Pure notification identity/retry rules. Does not send email or write data."""
from datetime import datetime, timedelta
from hashlib import sha256

MAX_DELIVERY_ATTEMPTS = 8


def email_message_id(notification_id: str) -> str:
    if not notification_id:
        raise ValueError("A persisted notification identity is required.")
    digest = sha256(notification_id.encode("utf-8")).hexdigest()
    return f"<{digest}@notifications.unisport.invalid>"


def retry_at(*, attempt: int, now: datetime, transient: bool) -> datetime | None:
    """Proposed bounded retry schedule; None means dead-letter/manual review."""
    if now.tzinfo is None or now.utcoffset() is None or attempt < 1:
        raise ValueError("Retry requires an aware clock and positive attempt count.")
    if not transient or attempt >= MAX_DELIVERY_ATTEMPTS:
        return None
    return now + timedelta(seconds=min(30 * 2 ** (attempt - 1), 3600))
