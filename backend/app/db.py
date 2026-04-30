from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .settings import get_settings


class Base(DeclarativeBase):
    pass


_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def _ensure_engine() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    global _engine, _session_factory
    if _engine is None or _session_factory is None:
        settings = get_settings()
        _engine = create_async_engine(settings.database_url, echo=False, future=True)
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)
    return _engine, _session_factory


def reset_engine() -> None:
    """Drop the cached engine. The next call rebuilds it from current settings.

    Used by tests that swap STORAGE_DIR / DATABASE_URL between cases.
    """
    global _engine, _session_factory
    _engine = None
    _session_factory = None


class _SessionFactoryProxy:
    def __call__(self) -> AsyncSession:
        _, factory = _ensure_engine()
        return factory()


SessionLocal = _SessionFactoryProxy()


async def init_db() -> None:
    from . import models  # noqa: F401  register tables

    engine, _ = _ensure_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncIterator[AsyncSession]:
    _, factory = _ensure_engine()
    async with factory() as session:
        yield session
