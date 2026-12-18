import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)


def log_database_failure(operation: str, error: Exception) -> None:
    # Driver messages can contain connection details, SQL and query parameters.
    driver_error = getattr(error, "orig", error)
    logger.warning(
        "%s database failure: %s (SQLSTATE %s)",
        operation, type(driver_error).__name__, getattr(driver_error, "sqlstate", None) or "unknown",
    )


database_url = settings.database_url

if database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    )


engine = create_engine(
    database_url,
    pool_pre_ping=True
)


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False
)
