"""Redis client and distributed lock utilities."""
from __future__ import annotations

import contextlib
from typing import AsyncGenerator

import redis.asyncio as aioredis

from core.config import settings

_redis_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    """Return (and lazily create) the shared async Redis connection pool."""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_pool


async def close_redis() -> None:
    global _redis_pool
    if _redis_pool:
        await _redis_pool.close()
        _redis_pool = None


@contextlib.asynccontextmanager
async def application_lock(
    application_id: str,
    timeout: int = settings.REDIS_LOCK_TIMEOUT,
) -> AsyncGenerator[bool, None]:
    """
    Async context manager that acquires a Redis-based distributed lock for an
    application.

    Raises a 409 HTTPException if the lock is already held.
    Yields ``True`` on success, releases the lock on exit.
    """
    from fastapi import HTTPException

    redis = await get_redis()
    lock_key = f"application_lock:{application_id}"

    acquired = await redis.set(lock_key, "locked", nx=True, ex=timeout)
    if not acquired:
        raise HTTPException(
            status_code=409,
            detail=f"Application {application_id} is currently locked. "
                   "Another operation is in progress.",
        )
    try:
        yield True
    finally:
        await redis.delete(lock_key)


async def cache_thread_state(application_id: str, state: dict, ttl: int = 3600) -> None:
    """Cache agentic thread state in Redis."""
    import json
    redis = await get_redis()
    await redis.setex(
        f"thread_state:{application_id}",
        ttl,
        json.dumps(state),
    )


async def get_thread_state(application_id: str) -> dict | None:
    """Retrieve cached agentic thread state from Redis."""
    import json
    redis = await get_redis()
    raw = await redis.get(f"thread_state:{application_id}")
    if raw:
        return json.loads(raw)
    return None


async def invalidate_thread_state(application_id: str) -> None:
    redis = await get_redis()
    await redis.delete(f"thread_state:{application_id}")
