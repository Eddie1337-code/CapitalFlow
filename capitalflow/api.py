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
                        observed_at, asset_type, market, instrument, sector, market_value_usd,
                        net_flow_usd, price_usd, price_change_1d, source, quality
                    ) VALUES(
                        :observed_at, :asset_type, :market, :instrument, :sector, :market_value_usd,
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
        if not asset_type and not market:
            rows = connection.execute(
                f"""
                SELECT o.observed_at, o.asset_type, o.market, o.instrument, o.market_value_usd,
                       o.net_flow_usd, o.price_usd, o.price_change_1d, o.source, o.quality, o.sector
                FROM observations o
                JOIN (
                    SELECT instrument, asset_type, market, MAX(observed_at) AS observed_at
                    FROM observations
                    GROUP BY instrument, asset_type, market
                ) latest
                  ON latest.instrument = o.instrument
                 AND latest.asset_type = o.asset_type
                 AND latest.market = o.market
                 AND latest.observed_at = o.observed_at
                ORDER BY o.observed_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        else:
            rows = connection.execute(
                f"""
                SELECT observed_at, asset_type, market, instrument, market_value_usd,
                       net_flow_usd, price_usd, price_change_1d, source, quality, sector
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


@app.get("/api/history")
def history(
    asset_type: str | None = None,
    market: str | None = None,
    instrument: str | None = None,
    days: int = Query(default=30, ge=2, le=365),
):
    clauses = []
    params = []
    if asset_type:
        clauses.append("asset_type = ?")
        params.append(asset_type)
    if market:
        clauses.append("market = ?")
        params.append(market)
    if instrument:
        clauses.append("instrument = ?")
        params.append(instrument)
    where = " AND ".join(clauses)
    if where:
        where = "WHERE " + where
    params.append(days)

    with connect() as connection:
        rows = connection.execute(
            f"""
            SELECT substr(observed_at, 1, 10) AS date, instrument, asset_type,
                   market, sector, AVG(price_usd) AS price_usd,
                   AVG(market_value_usd) AS market_value_usd
            FROM observations
            {where}
            GROUP BY substr(observed_at, 1, 10), instrument
            ORDER BY date DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


@app.get("/api/hierarchy")
def hierarchy():
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT o.asset_type, o.market, o.sector, o.instrument,
                   o.price_usd, o.market_value_usd, o.price_change_1d
            FROM observations o
            JOIN (
                SELECT instrument, MAX(observed_at) AS observed_at
                FROM observations
                GROUP BY instrument
            ) latest
              ON latest.instrument = o.instrument
             AND latest.observed_at = o.observed_at
            ORDER BY o.asset_type, o.market, o.sector, o.instrument
            """
        ).fetchall()

    tree = {}
    for row in rows:
        asset_type = row["asset_type"]
        market = row["market"]
        sector = row["sector"]
        tree.setdefault(asset_type, {}).setdefault(market, {}).setdefault(sector, [])
        tree[asset_type][market][sector].append({
            "instrument": row["instrument"],
            "price_usd": row["price_usd"],
            "market_value_usd": row["market_value_usd"],
            "change_1d": row["price_change_1d"],
        })
    return tree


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
