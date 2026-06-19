"""
Async Redis client helper.
"""
from functools import lru_cache

import redis.asyncio as aioredis

from app.core.config import get_settings


@lru_cache
def get_redis_pool() -> aioredis.Redis:
    """
    Returns a cached, lazily-created async Redis client backed by a
    connection pool. Safe to call repeatedly (e.g. as a FastAPI dependency).
    """
    settings = get_settings()
    return aioredis.from_url(
        settings.redis_url,
        decode_responses=True,
    )


async def ping_redis() -> bool:
    try:
        client = get_redis_pool()
        return bool(await client.ping())
    except Exception:
        return False
