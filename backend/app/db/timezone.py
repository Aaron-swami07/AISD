from sqlalchemy import event
from sqlalchemy.engine import Engine


def set_mysql_session_utc(dbapi_connection: object, _connection_record: object) -> None:
    """Set a newly opened MySQL DB-API connection's session timezone to UTC."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("SET SESSION time_zone = '+00:00'")
    finally:
        cursor.close()


def configure_mysql_utc_session(engine: Engine) -> None:
    """Initialize UTC on every new physical MySQL connection for this engine."""
    if engine.dialect.name == "mysql":
        event.listen(engine, "connect", set_mysql_session_utc)
