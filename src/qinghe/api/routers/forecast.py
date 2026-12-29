"""UC2 执行预报（M2 预报流水线）。"""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...data.schema import FloodEvent
from ...db import repository as repo
from ...model import XAJParams
from ...services.forecast import ForecastService
from ...services.plans import get_active_params
from ..deps import get_app_state, get_db
from ..schemas import ForecastRequest, ForecastResponse

router = APIRouter(prefix="/api/forecasts", tags=["UC2 执行预报"])


def _load_event(db: Session, event_id: str) -> FloodEvent:
    rec = repo.get_event(db, event_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"场次 {event_id} 不存在，请先导入数据")
    return FloodEvent(
        event_id=rec.event_id,
        start_time=rec.start_time,
        P=rec.P,
        E0=rec.E0,
        Q=rec.Q,
    )


@router.post("", response_model=ForecastResponse)
def run_forecast(req: ForecastRequest, request: Request, db: Session = Depends(get_db)):
    state = request.app.state
    area = getattr(state, "area_km2", 1240.0)
    dt = getattr(state, "dt_hours", 1.0)
    warning = req.warning_level if req.warning_level is not None else getattr(state, "warning_level", None)

    event = _load_event(db, req.event_id)

    # 方案参数：指定 plan_id 或使用当前激活方案或默认参数
    params = XAJParams()
    plan_id = req.plan_id
    plan_version = None
    if plan_id is not None:
        plan = repo.get_plan(db, plan_id)
        if not plan:
            raise HTTPException(status_code=404, detail="方案不存在")
        for k, v in plan.params.items():
            if hasattr(params, k):
                setattr(params, k, v)
        plan_version = plan.version
    else:
        active = repo.get_active_plan(db)
        if active is not None:
            plan_id = active.id
            plan_version = active.version
        params = get_active_params(db)

    svc = ForecastService(area_km2=area, dt_hours=dt, do_ensemble=req.do_ensemble)
    out = svc.execute(event, params, warning_level=warning)
    rec = svc.persist(db, out, plan_id=plan_id, plan_version=plan_version)
    db.commit()

    ensemble = None
    if out.ensemble is not None:
        ensemble = {
            "mean": [round(float(x), 4) for x in out.ensemble.Q_mean],
            "low": [round(float(x), 4) for x in out.ensemble.Q_low],
            "high": [round(float(x), 4) for x in out.ensemble.Q_high],
        }

    return ForecastResponse(
        forecast_id=out.forecast_id,
        event_id=out.event_id,
        status=rec.status,
        metrics=out.metrics.summary(),
        alert={"level": out.alert.level, "message": out.alert.message,
               "peak_value": out.alert.peak_value, "triggered": out.alert.triggered},
        output_Q=[round(float(x), 4) for x in out.Q],
        obs_Q=[None if np.isnan(x) else round(float(x), 4) for x in out.obs_Q],
        ensemble=ensemble,
    )


@router.get("/{forecast_id}")
def get_forecast(forecast_id: str, db: Session = Depends(get_db)):
    rec = repo.get_forecast(db, forecast_id)
    if not rec:
        raise HTTPException(status_code=404, detail="预报记录不存在")
    return {
        "forecast_id": rec.forecast_id,
        "event_id": rec.event_id,
        "plan_id": rec.plan_id,
        "plan_version": rec.plan_version,
        "status": rec.status,
        "correction_applied": rec.correction_applied,
        "metrics": rec.metrics,
        "params": rec.params_snapshot,
        "output_Q": rec.output_Q,
        "obs_Q": rec.obs_Q,
        "ensemble": rec.ensemble,
    }
