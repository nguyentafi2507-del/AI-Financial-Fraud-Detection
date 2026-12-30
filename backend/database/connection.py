"""Database connection and SQLAlchemy session lifecycle management."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.models import Base
from src.common.logging_config import get_logger

logger = get_logger(__name__)


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine supporting PostgreSQL (default) and SQLite (tests/local)."""
    if database_url.startswith("sqlite"):
        if database_url != "sqlite:///:memory:" and ":///" in database_url:
            db_path = Path(database_url.split(":///", 1)[1])
            db_path.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

    return create_engine(
        database_url,
        pool_pre_ping=True,
        future=True,
    )


class DatabaseManager:
    """Holds engine and session factory without leaking credentials in logs."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.engine: Engine = build_engine(database_url)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )

    def init_db(self) -> None:
        """Create tables if they do not yet exist (complemented by Alembic migrations)."""
        Base.metadata.create_all(bind=self.engine)

    def ping(self) -> bool:
        """Check live database connectivity without exposing credentials."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            logger.warning("Database connectivity check failed", extra={"error": str(exc)})
            return False

    def get_session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()
