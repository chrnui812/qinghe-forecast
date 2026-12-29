"""API 集成测试（UC1~UC5 全流程）。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from qinghe import config
from qinghe.data.synthetic import generate_events, write_package


@pytest.fixture()
def data_dir(tmp_path):
    events, basin = generate_events(n_calib=3, n_valid=1, seed=42)
    write_package(tmp_path / "data", events, basin)
    return tmp_path


@pytest.fixture()
def client(data_dir, monkeypatch):
    monkeypatch.setattr(config.settings, "db_url", f"sqlite:///{data_dir / 'test.db'}")
    monkeypatch.setattr(config.settings, "raw_dir", str(data_dir / "data"))
    monkeypatch.setattr(config.settings, "data_dir", str(data_dir))

    from qinghe.api.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_uc1_import_data(client, data_dir):
    r = client.post("/api/data/import", json={"source_dir": str(data_dir / "data")})
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] >= 3
    assert body["basin"]["area_km2"] > 0


def test_uc2_run_forecast(client, data_dir):
    client.post("/api/data/import", json={"source_dir": str(data_dir / "data")})
    events = client.get("/api/data/events").json()
    event_id = events[0]["event_id"]

    r = client.post("/api/forecasts", json={"event_id": event_id, "do_ensemble": True})
    assert r.status_code == 200
    body = r.json()
    assert body["forecast_id"]
    assert len(body["output_Q"]) > 0
    assert body["metrics"]["NSE"] is not None
    assert body["ensemble"] is not None


def test_uc3_query_results(client, data_dir):
    client.post("/api/data/import", json={"source_dir": str(data_dir / "data")})
    events = client.get("/api/data/events").json()
    client.post("/api/forecasts", json={"event_id": events[0]["event_id"]})

    r = client.get("/api/results")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_uc4_issue_product(client, data_dir):
    client.post("/api/data/import", json={"source_dir": str(data_dir / "data")})
    events = client.get("/api/data/events").json()
    fc = client.post("/api/forecasts", json={"event_id": events[0]["event_id"]}).json()
    fid = fc["forecast_id"]

    r = client.post(f"/api/products/{fid}/issue", json={"reviewer": "tester"})
    assert r.status_code == 200
    assert r.json()["issued"] is True


def test_uc5_plans_and_audit(client):
    r = client.post("/api/plans", json={"name": "方案A", "activate": True})
    assert r.status_code == 200
    plan_id = r.json()["id"]

    r = client.post(f"/api/plans/{plan_id}/activate")
    assert r.status_code == 200

    r = client.get("/api/audit")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_replay_consistency(client, data_dir):
    client.post("/api/data/import", json={"source_dir": str(data_dir / "data")})
    events = client.get("/api/data/events").json()
    fc = client.post("/api/forecasts", json={"event_id": events[0]["event_id"]}).json()
    fid = fc["forecast_id"]

    r = client.post(f"/api/audit/replay/{fid}")
    assert r.status_code == 200
    assert r.json()["consistent"] is True
