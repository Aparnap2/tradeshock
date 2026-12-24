"""Async SQLAlchemy 2 engine, session factory, and readiness check."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


@dataclass(slots=True)
class DatabaseHandle:
    """Managed async engine and session factory."""

    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]

    async def dispose(self) -> None:
        """Close pooled connections cleanly."""
        await self.engine.dispose()


def create_database_handle(
    database_url: str,
    *,
    echo: bool = False,
    connect_timeout_seconds: float = 5.0,
) -> DatabaseHandle:
    """Create an async SQLAlchemy engine and session factory with bounded timeout."""
    connect_args: dict[str, Any] = {}
    kwargs: dict[str, Any] = {"echo": echo, "pool_pre_ping": True}

    if database_url.startswith("postgresql+psycopg://"):
        connect_args["connect_timeout"] = max(1, int(connect_timeout_seconds))
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 5
    elif database_url.startswith("sqlite+aiosqlite://"):
        kwargs["pool_pre_ping"] = False

    if connect_args:
        kwargs["connect_args"] = connect_args

    engine = create_async_engine(database_url, **kwargs)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return DatabaseHandle(engine=engine, session_factory=session_factory)


async def check_database_readiness(
    handle: DatabaseHandle,
    *,
    timeout_seconds: float = 3.0,
) -> tuple[bool, float, str | None]:
    """Run ``SELECT 1`` within a bounded timeout without leaking connection details."""
    start = time.perf_counter()
    try:
        async with asyncio.timeout(timeout_seconds), handle.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except TimeoutError:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return False, latency_ms, "database_timeout"
    except Exception:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return False, latency_ms, "database_unavailable"
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return True, latency_ms, None
