"""
POST /ingest

Accepts a single log entry or a list of log entries, validates each with
Pydantic, and pushes each onto the Redis Stream "logs:raw" via XADD.

Returns:
  202 - accepted, with the count ingested and the stream entry IDs.
  429 - backpressure; the stream has grown past `max_stream_length`.
  422 - automatically raised by FastAPI/Pydantic on malformed payloads.
"""
from datetime import datetime
from typing import Union

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.redis_client import get_redis_pool

router = APIRouter()


class LogEntry(BaseModel):
    service: str = Field(..., min_length=1)
    level: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    timestamp: datetime


IngestPayload = Union[LogEntry, list[LogEntry]]


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest(payload: IngestPayload):
    settings = get_settings()
    redis = get_redis_pool()

    entries = payload if isinstance(payload, list) else [payload]

    if not entries:
        raise HTTPException(status_code=422, detail="Empty log list")

    current_length = await redis.xlen(settings.raw_log_stream)
    if current_length >= settings.max_stream_length:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Ingestion backpressure: stream '{settings.raw_log_stream}' "
                f"has {current_length} entries (limit {settings.max_stream_length})"
            ),
        )

    entry_ids = []
    for entry in entries:
        fields = {
            "service": entry.service,
            "level": entry.level,
            "message": entry.message,
            "timestamp": entry.timestamp.isoformat(),
        }
        entry_id = await redis.xadd(settings.raw_log_stream, fields)
        entry_ids.append(entry_id)

    return {"accepted": len(entry_ids), "ids": entry_ids}
