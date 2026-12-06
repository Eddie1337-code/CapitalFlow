from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .database import initialize, connect
from .metrics import build_snapshot
from .providers import fetch_public_markets


initialize()
app = FastAPI(
    title="CapitalFlow",
    version="0.1.0",
    description="Cross-market capital rotation monitoring",
)


@app.get("/api/health")
def health():
    with connect() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count, MAX(observed_at) AS latest FROM observations"
        ).fetchone()
    return {"status": "ok", "observations": row["count"], "latest": row["latest"]}


@app.post("/api/jobs/ingest")
def run_ingestion():
    records = fetch_public_markets()
    inserted = 0
    with connect() as connection:
        cursor = connection.execute(
            "INSERT INTO jobs(started_at, status) VALUES(datetime('now'), 'running')"
        )
        job_id = cursor.lastrowid
        try:
            for record in records:
                result = connection.execute(
                    """
                    INSERT OR IGNORE INTO observations(
                        observed_at, asset_type, market, instrument, market_value_usd,
                        net_flow_usd, price_usd, price_change_1d, source, quality
                    ) VALUES(
                        :observed_at, :asset_type, :market, :instrument, :market_value_usd,
                        :net_flow_usd, :price_usd, :price_change_1d, :source, :quality
                    )
                    """,
                    record,
                )
                inserted += result.rowcount
            connection.execute(
                "UPDATE jobs SET finished_at=datetime('now'), status='success', records=? WHERE id=?",
                (inserted, job_id),
            )
            connection.commit()
        except Exception as exc:
            connection.execute(
                "UPDATE jobs SET finished_at=datetime('now'), status='failed', error=? WHERE id=?",
                (str(exc), job_id),
            )
            connection.commit()
            raise HTTPException(status_code=500, detail=str(exc))
    return {"records_inserted": inserted}


@app.get("/api/observations")
def observations(
    asset_type: str | None = None,
    market: str | None = None,
    limit: int = Query(default=500, ge=1, le=5000),
):
    clauses = []
    params = []
    if asset_type:
        clauses.append("asset_type = ?")
        params.append(asset_type)
    if market:
        clauses.append("market = ?")
        params.append(market)
    where = " AND ".join(clauses)
    if where:
        where = "WHERE " + where
    params.append(limit)

    with connect() as connection:
        rows = connection.execute(
            f"""
            SELECT observed_at, asset_type, market, instrument, market_value_usd,
                   net_flow_usd, price_usd, price_change_1d, source, quality
            FROM observations
            {where}
            ORDER BY observed_at DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/snapshot")
def snapshot():
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT * FROM observations
            WHERE observed_at = (SELECT MAX(observed_at) FROM observations)
            """
        ).fetchall()
    return build_snapshot(rows)


@app.get("/api/jobs")
def jobs(limit: int = Query(default=20, ge=1, le=100)):
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


app.mount("/static", StaticFiles(directory="capitalflow/static"), name="static")


@app.get("/")
def index():
    return FileResponse("capitalflow/static/index.html")
