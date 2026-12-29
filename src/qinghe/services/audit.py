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
    event_E0: list[float],
    area_km2: float,
    dt_hours: float = 1.0,
) -> np.ndarray:
    """按预报记录中的参数快照与输入快照，重演一次预报。

    返回重演的流量过程（应与原始 output_Q 一致，用于校验留痕完整性）。
    """
    params = XAJParams()
    for k, v in rec.params_snapshot.items():
        if hasattr(params, k):
            setattr(params, k, float(v))

    # 从状态快照恢复（若存在），否则用默认初态
    state0 = None
    if rec.state_snapshot:
        state0 = XAJState.from_list(rec.state_snapshot)

    model = XinAnJiang(params, dt_hours=dt_hours)
    warmup = int(rec.input_snapshot.get("warmup", 0)) if isinstance(rec.input_snapshot, dict) else 0
    result = model.simulate_event(event_P, event_E0, area_km2=area_km2, warmup=warmup, state0=state0)
    return result.Q


def audit_history(session: Session, entity_id: str | None = None) -> list[AuditLog]:
    return repo.list_audits(session, entity_id=entity_id)
