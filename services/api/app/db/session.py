"""Engine and request-scoped sessions (synchronous SQLAlchemy 2 + psycopg 3).

One engine per process. Sizing: Render free tier runs 1 instance x 1 worker, so 5 + 5 connections
stays far below Neon's connection limit and leaves room for migrations and admin connections.
"""

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        pool_size=5,
        max_overflow=5,
        pool_timeout=10,
        pool_recycle=1800,
        pool_pre_ping=True,  # Neon/Render may drop idle connections
        # Never put bound parameter values (names, emails, messages) into exception text or logs.
        hide_parameters=True,
    )


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """One session per request; services own commits. Rolled back if the request fails mid-transaction."""
    session = get_sessionmaker()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
