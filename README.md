# CapitalFlow

CapitalFlow is a cross-market monitoring prototype for tracking public market data and constructing a daily capital-rotation view.

## Initial scope

- Major US, German, European, Japanese and Chinese/Hong Kong equity indexes
- Top crypto assets by market capitalization
- Public index and cryptocurrency market data
- Daily snapshots stored in SQLite
- REST API for snapshots and ingestion status

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn capitalflow.api:app --reload
```

Open http://127.0.0.1:8000.

## API

- GET /api/health
- POST /api/jobs/ingest
- GET /api/observations
- GET /api/snapshot
- GET /api/jobs
