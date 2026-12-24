"""Atomic PostgreSQL-backed rate limiter (survives restarts & multi-replica APIs)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def consume_rate_limit(
    session: AsyncSession,
    *,
    bucket_key: str,
    max_attempts: int = 30,
    window_seconds: int = 60,
) -> bool:
    """Atomically increment ``bucket_key`` and return True if request is allowed."""
    now = datetime.now(UTC)
    cutoff = now - timedelta(seconds=window_seconds)
    result = await session.execute(
        text(
            """
            INSERT INTO observability.rate_limit_buckets (bucket_key, window_start, attempt_count)
            VALUES (:key, :now, 1)
            ON CONFLICT (bucket_key) DO UPDATE SET
                window_start = CASE
                    WHEN observability.rate_limit_buckets.window_start < :cutoff THEN :now
                    ELSE observability.rate_limit_buckets.window_start
                END,
                attempt_count = CASE
                    WHEN observability.rate_limit_buckets.window_start < :cutoff THEN 1
                    ELSE observability.rate_limit_buckets.attempt_count + 1
                END
            RETURNING attempt_count
            """
        ),
        {"key": bucket_key[:255], "now": now, "cutoff": cutoff},
    )
    count = int(result.scalar_one())
    await session.commit()
    return count <= max_attempts
