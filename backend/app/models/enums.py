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
