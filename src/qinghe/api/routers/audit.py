"""M5 留痕：操作记录查询与预报回放。"""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from ...db import repository as repo
from ...services.audit import audit_history, replay_forecast
from ..deps import get_app_state, get_db

router = APIRouter(prefix="/api/audit", tags=["M5 留痕回放"])


@router.get("")
def list_audit(entity_id: str | None = Query(None), db: Session = Depends(get_db)):
    logs = audit_history(db, entity_id=entity_id)
    return [
        {
            "id": l.id,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "action": l.action,
            "detail": l.detail,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.post("/replay/{forecast_id}")
def replay(forecast_id: str, request: Request, db: Session = Depends(get_db)):
    rec = repo.get_forecast(db, forecast_id)
    if not rec:
        raise HTTPException(status_code=404, detail="预报记录不存在")

    ev = repo.get_event(db, rec.event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="场次数据不存在")

    area = getattr(request.app.state, "area_km2", 1240.0)
    dt = getattr(request.app.state, "dt_hours", 1.0)
    q = replay_forecast(rec, ev.P, ev.E0, area, dt_hours=dt)

    original = np.asarray(rec.output_Q, dtype=float)
    diff = float(np.max(np.abs(q - original))) if original.size == q.size else np.nan

    return {
        "forecast_id": forecast_id,
        "replayed_Q": [round(float(x), 4) for x in q],
        "original_Q": rec.output_Q,
        "max_abs_diff": round(diff, 6),
        "consistent": diff < 1e-6,
    }
