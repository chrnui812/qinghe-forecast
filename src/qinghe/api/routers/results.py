"""UC3 结果查询（M3 结果管理）。"""

from __future__ import annotations

import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ...db import repository as repo
from ...services import plotting, results as results_svc
from ..deps import get_db

router = APIRouter(prefix="/api/results", tags=["UC3 结果查询"])


@router.get("")
def list_forecasts(
    event_id: str | None = Query(None),
    limit: int = Query(100, le=500),
    db: Session = Depends(get_db),
):
    recs = results_svc.list_forecasts(db, event_id=event_id, limit=limit)
    return [results_svc.forecast_summary(r) for r in recs]


@router.get("/forecasts/{forecast_id}")
def forecast_detail(forecast_id: str, db: Session = Depends(get_db)):
    rec = results_svc.get_forecast(db, forecast_id)
    if not rec:
        raise HTTPException(status_code=404, detail="预报记录不存在")
    return results_svc.forecast_detail(rec)


@router.get("/forecasts/{forecast_id}/hydrograph.png")
def hydrograph_png(forecast_id: str, db: Session = Depends(get_db)):
    rec = results_svc.get_forecast(db, forecast_id)
    if not rec:
        raise HTTPException(status_code=404, detail="预报记录不存在")

    ensemble = None
    if rec.ensemble:
        import numpy as np

        members = np.array(rec.ensemble)
        ensemble = {
            "mean": members.mean(axis=0).tolist(),
            "low": np.percentile(members, 5, axis=0).tolist(),
            "high": np.percentile(members, 95, axis=0).tolist(),
        }

    buf = io.BytesIO()
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        plotting.plot_hydrograph(
            rec.output_Q, obs_Q=rec.obs_Q, ensemble=ensemble,
            title=f"预报过程线 {forecast_id}（{rec.event_id}）",
            out_path=tmp.name,
        )
        tmp.seek(0)
        data = open(tmp.name, "rb").read()

    return Response(content=data, media_type="image/png")
