"""Database engine, session management, and schema initialization."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from config import DATABASE_URL
from models.database_models import Base


class DatabaseConnectionError(RuntimeError):
    """Raised when the database engine cannot be created or reached."""


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Ensure SQLite enforces foreign key constraints on every connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def build_engine(database_url: Optional[str] = None) -> Engine:
    """Create a configured SQLAlchemy Engine for SQLite or MySQL."""
    url = database_url or DATABASE_URL
    try:
        kwargs: dict = {"future": True}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
            if url in {"sqlite://", "sqlite:///:memory:"}:
                kwargs["poolclass"] = StaticPool
        else:
            kwargs["pool_pre_ping"] = True

        engine = create_engine(url, **kwargs)
        if url.startswith("sqlite"):
            event.listen(engine, "connect", _configure_sqlite_pragmas)
        return engine
    except ModuleNotFoundError as exc:
        raise DatabaseConnectionError(
            f"Database driver missing for URL '{url}': {exc}. "
            "If using MySQL, install PyMySQL (e.g. 'pip install pymysql')."
        ) from exc
    except Exception as exc:
        raise DatabaseConnectionError(
            f"Unable to initialize database engine for '{url}': {exc}"
        ) from exc


engine: Engine = build_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def create_session_factory(custom_engine: Engine) -> sessionmaker[Session]:
    """Create a session factory bound to a custom SQLAlchemy engine (useful for tests)."""
    return sessionmaker(
        bind=custom_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )


def init_db(custom_engine: Optional[Engine] = None) -> None:
    """Create all database tables if they do not already exist and verify connectivity."""
    target_engine = custom_engine or engine
    try:
        with target_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        Base.metadata.create_all(bind=target_engine)
    except SQLAlchemyError as exc:
        raise DatabaseConnectionError(
            f"Database connection or schema initialization failed: {exc}"
        ) from exc


@contextmanager
def get_session(
    session_factory: Optional[sessionmaker[Session]] = None,
) -> Generator[Session, None, None]:
    """Transactional session context manager with automatic rollback on exception."""
    factory = session_factory or SessionLocal
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
