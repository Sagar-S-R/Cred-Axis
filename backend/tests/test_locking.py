"""
Locking behavior tests — validates Redis distributed locking.

These are unit tests for the Redis lock logic, not integration tests.
"""
import asyncio
import pytest


@pytest.mark.asyncio
async def test_double_lock_raises_409(monkeypatch):
    """Acquiring the same lock twice should raise HTTPException 409."""
    import fakeredis.aioredis as fakeredis
    from unittest.mock import AsyncMock, patch

    fake = fakeredis.FakeRedis()

    async def fake_get_redis():
        return fake

    with patch("backend.core.redis_client.get_redis", new=AsyncMock(return_value=fake)):
        from core.redis_client import application_lock
        from fastapi import HTTPException

        async with application_lock("test-app-id-123"):
            with pytest.raises(HTTPException) as exc_info:
                async with application_lock("test-app-id-123"):
                    pass
            assert exc_info.value.status_code == 409

    # After context exits, lock should be released
    lock_val = await fake.get("application_lock:test-app-id-123")
    assert lock_val is None
