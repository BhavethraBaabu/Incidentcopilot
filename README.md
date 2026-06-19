# IncidentCopilot

An AI-powered on-call assistant that ingests logs, clusters anomalies, and proposes root-cause hypotheses with citations — automating the first-pass triage an on-call engineer normally does by hand (grep logs, check dashboards, guess root cause) and turning it into a structured, evidence-backed hypothesis in seconds.

## What this is NOT yet

This is **Day 1 of a 7-day MVP build**. As of today this repo only has: repo scaffold, Docker Compose (Postgres+pgvector, Redis), `/ingest` + `/health` endpoints, and a synthetic log generator writing to a Redis Stream. It does **not yet** have embedding workers, clustering, RAG/runbook retrieval, the root-cause orchestrator, a dashboard, or a deployment. See [`IncidentCopilot_PRD.md`](./IncidentCopilot_PRD.md) for the full system design and the 7-day milestone plan.

## Tech stack

Python 3.11 · FastAPI · Pydantic v2 · Redis (Streams) · Postgres + pgvector · Docker Compose · GitHub Actions

## Run it locally

```bash
cp .env.example .env
docker-compose up --build
```

- API: http://localhost:8000
- Health check: http://localhost:8000/health
- Ingest endpoint: http://localhost:8000/ingest

Generate synthetic traffic against a running instance:

```bash
cd scripts
pip install httpx
python log_generator.py --rate 5 --duration 60 --anomaly-burst
```

## Run tests

```bash
cd backend
pip install -r requirements.txt
PYTHONPATH=. pytest tests/ -v
```
