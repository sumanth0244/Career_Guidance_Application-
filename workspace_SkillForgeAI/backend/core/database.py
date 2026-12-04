"""Database configuration and session management."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import NullPool
from contextlib import contextmanager
from typing import Generator

from core.config import settings


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


# Normalize database URL and configure engine
database_url = settings.DATABASE_URL
is_sqlite = database_url.startswith("sqlite")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg2://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg2://", 1)

engine_kwargs = {"echo": settings.DEBUG}
if is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_pre_ping"] = True
    if settings.ENVIRONMENT == "test":
        engine_kwargs["poolclass"] = NullPool

# Create engine
engine = create_engine(database_url, **engine_kwargs)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator:
    """Dependency for FastAPI to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context() -> Generator:
    """Context manager for database session outside of FastAPI."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize database tables and apply non-destructive SQLite column migrations."""
    import models  # noqa: F401 - ensure all models are registered before create_all
    Base.metadata.create_all(bind=engine)
    if is_sqlite:
        with engine.begin() as conn:
            cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(students)").fetchall()}
            if "onboarding_status" not in cols:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN onboarding_status VARCHAR(50) NOT NULL DEFAULT 'account_created'")
            if "active_task_id" not in cols:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN active_task_id VARCHAR(100)")
            if "active_profile_id" not in cols:
                conn.exec_driver_sql("ALTER TABLE students ADD COLUMN active_profile_id INTEGER")