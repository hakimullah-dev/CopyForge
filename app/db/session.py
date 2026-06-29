"""
Async database engine and session factory.

Production usage (FastAPI):
    from app.db.session import get_session

    @router.get("/jobs")
    async def list_jobs(session: AsyncSession = Depends(get_session)):
        ...

Test usage:
    Create your own engine with create_async_engine("sqlite+aiosqlite:///:memory:", ...)
    and build a session factory directly — do not rely on get_session in tests.
"""
from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings

# Module-level singletons, initialised lazily on first use.
_engine: AsyncEngine | None = None
_factory: async_sessionmaker[AsyncSession] | None = None


def _get_factory() -> async_sessionmaker[AsyncSession]:
    global _engine, _factory
    if _factory is None:
        url = get_settings().database_url
        _engine = create_async_engine(url, echo=False, pool_pre_ping=True)
        _factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)
    return _factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields a managed AsyncSession.

    The session is automatically closed (but NOT committed) after the
    request.  Repository functions that mutate state must call
    ``await session.commit()`` before returning.
    """
    factory = _get_factory()
    async with factory() as session:
        yield session


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """
    FastAPI dependency — returns the global async session factory.

    Inject this into route handlers that need to pass the factory to a
    background task (which runs outside the request lifetime and cannot
    rely on the per-request ``get_session`` dependency).
    Override via ``app.dependency_overrides`` in tests.
    """
    return _get_factory()


def make_session_factory(url: str) -> async_sessionmaker[AsyncSession]:
    """
    Build an independent session factory from a given URL.

    Used in tests and CLI scripts where the global singleton should not
    be touched.
    """
    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
