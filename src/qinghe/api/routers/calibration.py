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
def run_calibration(request: Request, max_evals: int = 2000, seed: int = 0,
                    db: Session = Depends(get_db)):
    """对已入库场次做 SCE-UA 率定，结果写入并激活为方案。

    按用途字段区分：非"检验"场次用于率定，"检验"场次用于检验。
    """
    state = request.app.state
    area = getattr(state, "area_km2", None)
    if not area:
        raise HTTPException(status_code=400, detail="请先导入数据（UC1）")

    events = [FloodEvent(event_id=r.event_id, purpose=r.purpose,
                         P=r.P, EM=r.EM, Q=r.Q, state0=r.state0 or {})
              for r in repo.list_events(db)]
    if len(events) < 2:
        raise HTTPException(status_code=400, detail="至少需要 2 场洪水")

    calib_events = [e for e in events if e.purpose != "检验"]
    valid_events = [e for e in events if e.purpose == "检验"]
    if not calib_events:
        raise HTTPException(status_code=400, detail="没有率定场次")

    cal = Calibrator(basin_area_km2=area, dt_hours=getattr(state, "dt_hours", 6.0))
    best, cal_metrics = cal.calibrate(calib_events, init_params=XAJParams(), max_evals=max_evals, seed=seed)

    plan = create_plan_from_params(db, "率定方案", best, "自动率定结果", activate=True)

    validation = {}
    for ev in valid_events:
        validation[ev.event_id] = cal.run_event(ev, best).metrics.summary()

    db.commit()
    return {
        "plan_id": plan.id,
        "plan_version": plan.version,
        "calibration_events": [e.event_id for e in calib_events],
        "validation_events": [e.event_id for e in valid_events],
        "calibration_nse": {eid: m.summary()["NSE"] for eid, m in cal_metrics.items()},
        "validation_metrics": validation,
        "params": best.to_dict(),
    }
