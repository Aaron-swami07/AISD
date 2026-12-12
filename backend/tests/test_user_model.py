from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.user import UserPublicResponse


@pytest.fixture
def sqlite_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_supported_roles_enum() -> None:
    assert [role.value for role in UserRole] == [
        "STUDENT",
        "SPORTS_COORDINATOR",
        "ADMINISTRATOR",
    ]


def test_user_model_defaults_and_email_normalization(sqlite_session: Session) -> None:
    user = User(
        full_name="Aarav Sharma",
        email="  Aarav.Sharma@University.EDU ",
        password_hash=hash_password("CampusPlay2026"),
    )
    sqlite_session.add(user)
    sqlite_session.commit()
    sqlite_session.refresh(user)

    assert user.id is not None
    assert len(user.id) == 36
    assert user.email == "aarav.sharma@university.edu"
    assert user.role == UserRole.STUDENT
    assert user.is_email_verified is False
    assert user.is_active is True
    assert user.created_at is not None
    assert user.updated_at is not None


def test_user_model_enforces_unique_normalized_email(sqlite_session: Session) -> None:
    first = User(
        full_name="Student One",
        email="player@university.edu",
        password_hash=hash_password("CampusPlay2026"),
    )
    sqlite_session.add(first)
    sqlite_session.commit()

    duplicate = User(
        full_name="Student Two",
        email="PLAYER@UNIVERSITY.EDU",
        password_hash=hash_password("CampusPlay2026"),
    )
    sqlite_session.add(duplicate)
    with pytest.raises(IntegrityError):
        sqlite_session.commit()
    sqlite_session.rollback()


def test_user_timestamps_are_utc_and_exposed_as_utc(sqlite_session: Session) -> None:
    user = User(
        full_name="Time User",
        email="time@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
    )
    sqlite_session.add(user)
    sqlite_session.commit()
    sqlite_session.refresh(user)

    assert user.created_at.tzinfo is timezone.utc
    assert user.updated_at.tzinfo is timezone.utc

    public = UserPublicResponse.model_validate(user)
    assert public.created_at.tzinfo is timezone.utc


def test_user_datetime_persistence_normalizes_offset_to_utc(sqlite_session: Session) -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    created_at = datetime(2026, 12, 11, 21, 30, 12, 123456, tzinfo=offset)
    user = User(
        full_name="Offset Time User",
        email="offset-time@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        created_at=created_at,
        updated_at=created_at,
    )
    sqlite_session.add(user)
    sqlite_session.commit()
    sqlite_session.refresh(user)

    expected = datetime(2026, 12, 11, 16, 0, 12, 123456, tzinfo=timezone.utc)
    assert user.created_at == expected
    assert user.updated_at == expected
