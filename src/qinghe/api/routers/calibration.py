"""一期能力接入：对已入库场次率定，并将最优参数落成激活方案。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...calibration.calibrator import Calibrator
from ...data.schema import FloodEvent
from ...db import repository as repo
from ...model import XAJParams
from ...services.plans import create_plan_from_params
from ..deps import get_app_state, get_db

router = APIRouter(prefix="/api/calibration", tags=["一期率定"])


@router.post("/run")
def run_calibration(
    request: Request,
    max_evals: int = 1000,
    seed: int = 0,
    db: Session = Depends(get_db),
):
    """对已入库场次做 SCE-UA 率定，结果写入并激活为方案。

    留最后一场做检验，其余用于率定。返回率定与检验指标。
    """
    state = request.app.state
    area = getattr(state, "area_km2", None)
    if not area:
        raise HTTPException(status_code=400, detail="请先导入数据（UC1）")

    events = [FloodEvent(event_id=r.event_id, P=r.P, E0=r.E0, Q=r.Q) for r in repo.list_events(db)]
    if len(events) < 2:
        raise HTTPException(status_code=400, detail="至少需要 2 场洪水")

    calib_events, valid_event = events[:-1], events[-1]
    cal = Calibrator(basin_area_km2=area, dt_hours=getattr(state, "dt_hours", 1.0))
    best, cal_metrics = cal.calibrate(calib_events, init_params=XAJParams(), max_evals=max_evals, seed=seed)

    # 落成激活方案
    plan = create_plan_from_params(db, "率定方案", best, "自动率定结果", activate=True)
    valid = cal.run_event(valid_event, best).metrics

    db.commit()
    return {
        "plan_id": plan.id,
        "plan_version": plan.version,
        "calibration_events": [e.event_id for e in calib_events],
        "validation_event": valid_event.event_id,
        "calibration_nse": {eid: m.summary()["NSE"] for eid, m in cal_metrics.items()},
        "validation_metrics": valid.summary(),
        "params": best.to_dict(),
    }
