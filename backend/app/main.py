"""
IncidentCopilot backend - FastAPI app entrypoint.
"""
from fastapi import FastAPI

from app.api import health, ingest

app = FastAPI(
    title="IncidentCopilot",
    description="Log ingestion and incident-analysis backend.",
    version="0.1.0",
)

app.include_router(health.router)
app.include_router(ingest.router)


@app.get("/")
async def root():
    return {"name": "IncidentCopilot", "status": "running"}
