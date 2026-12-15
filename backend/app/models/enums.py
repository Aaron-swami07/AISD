from enum import Enum


class UserRole(str, Enum):
    """Supported application user roles."""

    STUDENT = "STUDENT"
    SPORTS_COORDINATOR = "SPORTS_COORDINATOR"
    ADMINISTRATOR = "ADMINISTRATOR"


class SportCategory(str, Enum):
    """Supported university sport categories."""

    INDOOR = "INDOOR"
    OUTDOOR = "OUTDOOR"


class GameStatus(str, Enum):
    """Persisted lifecycle states for a game."""

    CONFIRMED = "CONFIRMED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    CLOSED = "CLOSED"
    ENDED_EARLY = "ENDED_EARLY"


class ParticipantStatus(str, Enum):
    """Seat participation state; LEFT records a released participation."""

    CONFIRMED = "CONFIRMED"
    LEFT = "LEFT"


class CollegeTimeSlotStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    CANCELLED = "CANCELLED"


class GameParticipationEventType(str, Enum):
    JOINED = "JOINED"
    LEFT = "LEFT"
    UNDO_LEFT = "UNDO_LEFT"
