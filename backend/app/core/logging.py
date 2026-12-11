import logging
import sys


def configure_logging(log_level: str = "INFO", debug: bool = False) -> None:
    """Configure application logging once without exposing sensitive details."""
    resolved_level = logging.DEBUG if debug else getattr(logging, log_level.upper(), logging.INFO)

    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=resolved_level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            stream=sys.stdout,
        )
    else:
        root_logger.setLevel(resolved_level)

    logging.getLogger("app").setLevel(resolved_level)

    # Avoid duplicate SQLAlchemy logs when engine echo=True attaches its own handler.
    sqlalchemy_logger = logging.getLogger("sqlalchemy.engine.Engine")
    if sqlalchemy_logger.handlers:
        sqlalchemy_logger.propagate = False
