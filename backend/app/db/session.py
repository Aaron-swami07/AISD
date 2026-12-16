
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from fastapi import Request
from app.services.sports_route_policy import rules
from app.services.deployment_scope import normalized_route_template
from app.db.timezone import configure_mysql_utc_session


# Build the database URL safely
DATABASE_URL = URL.create(
    drivername="mysql+pymysql",
    username=settings.DB_USER,
    password=settings.DB_PASSWORD,
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    database=settings.DB_NAME,
)


# Create the database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    echo=False,
    hide_parameters=True,
    connect_args={"init_command": "SET SESSION TRANSACTION READ WRITE"},
)
configure_mysql_utc_session(engine)
read_engine=create_engine(DATABASE_URL,pool_pre_ping=True,echo=False,hide_parameters=True,connect_args={"init_command":"SET SESSION TRANSACTION READ ONLY"})
configure_mysql_utc_session(read_engine)


# Create database sessions
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def get_db(request: Request) -> Generator[Session, None, None]:
    """Provide a request-scoped database session and close it reliably."""
    # Outside the versioned router (e.g. health/db), always read-only.
    selected=read_engine
    if request.url.path.startswith(settings.API_V1_PREFIX+'/'):
        template=normalized_route_template(getattr(request.scope.get('route'),'path',''),request.url.path,settings.API_V1_PREFIX)
        rule=rules().get((request.method,template[len(settings.API_V1_PREFIX):]))
        if rule is not None and rule.mutates:selected=engine
    db = Session(bind=selected,autoflush=False)
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
