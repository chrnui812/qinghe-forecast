"""API 集成测试（UC1~UC5 全流程，真实官方数据包）。"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from qinghe import config

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config.settings, "db_url", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(config.settings, "raw_dir", str(DATA_DIR))

    from qinghe.api.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_uc1_import_data(client):
    r = client.post("/api/data/import", json={"source_dir": str(DATA_DIR)})
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] == 4
    assert body["basin"]["area_km2"] == 2000.0
    assert body["basin"]["warning_level"] == 500.0


def test_uc2_run_forecast(client):
    client.post("/api/data/import", json={"source_dir": str(DATA_DIR)})
    r = client.post("/api/forecasts", json={"event_id": "event2", "do_ensemble": True})
    assert r.status_code == 200
    body = r.json()
    assert body["forecast_id"]
    assert len(body["output_Q"]) == 40
    assert body["metrics"]["NSE"] is not None
    assert body["ensemble"] is not None


def test_uc3_query_results(client):
    client.post("/api/data/import", json={"source_dir": str(DATA_DIR)})
    client.post("/api/forecasts", json={"event_id": "event1"})
    r = client.get("/api/results")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_uc4_issue_product(client):
    client.post("/api/data/import", json={"source_dir": str(DATA_DIR)})
    fc = client.post("/api/forecasts", json={"event_id": "event2"}).json()
    fid = fc["forecast_id"]
    r = client.post(f"/api/products/{fid}/issue", json={"reviewer": "tester"})
    assert r.status_code == 200
    assert r.json()["issued"] is True


def test_uc5_plans_and_audit(client):
    r = client.post("/api/plans", json={"name": "方案A", "activate": True})
    assert r.status_code == 200
    plan_id = r.json()["id"]
    assert client.post(f"/api/plans/{plan_id}/activate").status_code == 200
    assert client.get("/api/audit").status_code == 200


def test_replay_consistency(client):
    client.post("/api/data/import", json={"source_dir": str(DATA_DIR)})
    fc = client.post("/api/forecasts", json={"event_id": "event1"}).json()
    fid = fc["forecast_id"]
    r = client.post(f"/api/audit/replay/{fid}")
    assert r.status_code == 200
    assert r.json()["consistent"] is True
