"""
GET /health

Checks connectivity to Postgres and Redis. Returns 200 if both are
reachable, 503 otherwise (with a body indicating which dependency failed).
"""
import asyncpg
from fastapi import APIRouter, Response

from app.core.config import get_settings
from app.core.redis_client import ping_redis

router = APIRouter()


async def _check_postgres() -> bool:
    settings = get_settings()
    try:
        conn = await asyncpg.connect(settings.postgres_dsn, timeout=2)
        try:
            await conn.execute("SELECT 1")
        finally:
            await conn.close()
        return True
    except Exception:
        return False


@router.get("/health")
async def health(response: Response) -> dict:
    postgres_ok = await _check_postgres()
    redis_ok = await ping_redis()

    healthy = postgres_ok and redis_ok
    response.status_code = 200 if healthy else 503

    return {
        "status": "ok" if healthy else "unhealthy",
        "postgres": postgres_ok,
        "redis": redis_ok,
    }
