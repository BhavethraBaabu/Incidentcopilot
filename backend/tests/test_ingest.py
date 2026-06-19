"""
Tests for POST /ingest.
"""
import pytest

VALID_PAYLOAD = {
    "service": "checkout-api",
    "level": "ERROR",
    "message": "Failed to create order 123456: upstream timeout",
    "timestamp": "2026-06-19T12:00:00Z",
}


@pytest.mark.asyncio
async def test_ingest_valid_single_payload_returns_202(client):
    resp = await client.post("/ingest", json=VALID_PAYLOAD)
    assert resp.status_code == 202
    body = resp.json()
    assert body["accepted"] == 1
    assert len(body["ids"]) == 1


@pytest.mark.asyncio
async def test_ingest_valid_list_payload_returns_202(client):
    payload = [VALID_PAYLOAD, {**VALID_PAYLOAD, "service": "auth-service"}]
    resp = await client.post("/ingest", json=payload)
    assert resp.status_code == 202
    body = resp.json()
    assert body["accepted"] == 2
    assert len(body["ids"]) == 2


@pytest.mark.asyncio
async def test_ingest_malformed_payload_returns_422(client):
    malformed = {"service": "checkout-api", "level": "ERROR"}  # missing message/timestamp
    resp = await client.post("/ingest", json=malformed)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_ingest_bad_timestamp_returns_422(client):
    bad = {**VALID_PAYLOAD, "timestamp": "not-a-timestamp"}
    resp = await client.post("/ingest", json=bad)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_ingest_backpressure_returns_429(client, fake_redis, monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "max_stream_length", 1)
    # Pre-fill the stream past the threshold.
    await fake_redis.xadd(settings.raw_log_stream, {"service": "x", "level": "INFO", "message": "x", "timestamp": "x"})

    resp = await client.post("/ingest", json=VALID_PAYLOAD)
    assert resp.status_code == 429
