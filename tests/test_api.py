import tempfile
from pathlib import Path
import capitalflow.database as database

database.DATABASE_PATH = Path(tempfile.mkstemp(suffix=".db")[1])

from fastapi.testclient import TestClient
from capitalflow.api import app


client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_snapshot_is_list():
    response = client.get("/api/snapshot")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_dashboard():
    response = client.get("/")
    assert response.status_code == 200
    assert "CapitalFlow" in response.text


def test_overview():
    response = client.get("/api/overview")
    assert response.status_code == 200
    assert "markets" in response.json()


def test_history():
    response = client.get("/api/history?asset_type=crypto&instrument=BTC&days=30")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
