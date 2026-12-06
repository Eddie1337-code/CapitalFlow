# CapitalFlow

CapitalFlow is a cross-market monitoring prototype for tracking public market data and constructing a daily capital-rotation view.

## Initial scope

- Major US, German, European, Japanese and Chinese/Hong Kong equity indexes
- US equity sectors
- Top crypto assets by market capitalization with 30-day history
- Gold, silver, crude oil, natural gas and copper
- Major currencies and the US dollar index
- US real-estate proxies
- Market overview with actual crypto market capitalization
- Five major US stock-sector proxies
- Top-20 crypto drilldown
- 30-day market and instrument charts
- Commodities, currencies and real-estate drilldowns
- SQLite snapshots and REST API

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
