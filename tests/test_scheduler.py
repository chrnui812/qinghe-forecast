"""定时起报（M2）单元测试。"""

from __future__ import annotations

import types

from qinghe import config
from qinghe.data.loader import load_data_package
from qinghe.db import repository as repo
from qinghe.db.database import get_session, init_db
from qinghe.db.models import FloodEventRecord
from qinghe.services import scheduler


def _seed(tmp_path) -> None:
    init_db(f"sqlite:///{tmp_path / 'test.db'}")
    pkg = load_data_package(config.settings.raw_dir)
    with get_session() as db:
        for ev in pkg.events:
            rec = FloodEventRecord(
                event_id=ev.event_id, purpose=ev.purpose, start_time=ev.start_time,
                area_km2=pkg.basin.area_km2, P=ev.P, EM=ev.EM, Q=ev.Q,
                state0=ev.state0 or {},
            )
            repo.save_event(db, rec)
        db.commit()


def test_scheduled_forecast_runs(tmp_path):
    _seed(tmp_path)
    state = types.SimpleNamespace(
        area_km2=2000.0, dt_hours=6.0,
        warning_level=500.0, guarantee_level=900.0, scenarios=[],
    )
    result = scheduler.run_scheduled_forecast(state)

    assert result is not None
    assert result["event_id"] in {"event1", "event2", "event3", "event4"}
    assert result["forecast_id"]

    with get_session() as db:
        assert len(repo.list_forecasts(db)) >= 1
        assert len(repo.list_audits(db)) >= 1
