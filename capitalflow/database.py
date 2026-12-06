import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__import__("os").environ.get("CAPITALFLOW_DB", "capitalflow.db"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    observed_at TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    market TEXT NOT NULL,
    instrument TEXT NOT NULL,
    sector TEXT NOT NULL DEFAULT 'General',
    market_value_usd REAL,
    net_flow_usd REAL,
    price_usd REAL,
    price_change_1d REAL,
    source TEXT NOT NULL,
    quality TEXT NOT NULL,
    UNIQUE(observed_at, asset_type, market, instrument, source)
);

CREATE INDEX IF NOT EXISTS idx_observations_lookup
ON observations(asset_type, market, instrument, observed_at);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    records INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
"""


def connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


def initialize() -> None:
    with connect() as connection:
        connection.executescript(SCHEMA)
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(observations)").fetchall()}
        if "sector" not in columns:
            connection.execute("ALTER TABLE observations ADD COLUMN sector TEXT NOT NULL DEFAULT 'General'")
