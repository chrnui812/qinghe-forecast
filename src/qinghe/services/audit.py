"""M5 留痕：每次预报可回放（输入快照 + 版本 + 操作记录）。"""

from __future__ import annotations

import numpy as np
from sqlalchemy.orm import Session

from ..db import repository as repo
from ..db.models import AuditLog, ForecastRecord
from ..model import XinAnJiang, XAJParams, XAJState


def replay_forecast(
    rec: ForecastRecord,
    event_P: list[float],
    event_EM: list[float],
    area_km2: float,
    dt_hours: float = 6.0,
) -> np.ndarray:
    """按预报记录中的参数快照与初始状态快照，重演一次预报。"""
    params = XAJParams()
    for k, v in rec.params_snapshot.items():
        if hasattr(params, k):
            setattr(params, k, float(v))

    state0 = XAJState.from_list(rec.state_snapshot) if rec.state_snapshot else XAJState()
    model = XinAnJiang(params, area_km2=area_km2, dt_hours=dt_hours)
    result = model.run(event_P, event_EM, state0=state0)
    return result.Q


def audit_history(session: Session, entity_id: str | None = None) -> list[AuditLog]:
    return repo.list_audits(session, entity_id=entity_id)
