"""
Shared pytest fixtures.

Tests run against a fake in-memory Redis (fakeredis) so the suite doesn't
require a live Redis/Postgres instance. We monkeypatch the cached
get_redis_pool() used by the app so both /ingest and /health hit the fake.
"""
import fakeredis.aioredis
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core import redis_client
from app.main import app


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)

    # Bypass the lru_cache and force every call site to use our fake client.
    monkeypatch.setattr(redis_client, "get_redis_pool", lambda: fake)
    monkeypatch.setattr(
        "app.api.ingest.get_redis_pool", lambda: fake
    )
    return fake


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
