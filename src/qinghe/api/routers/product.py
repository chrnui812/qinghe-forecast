"""UC4 产品签发：预报产品生成与签发。"""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db import repository as repo
from ..deps import get_db
from ..schemas import IssueRequest

router = APIRouter(prefix="/api/products", tags=["UC4 产品签发"])


def _product_payload(rec) -> dict:
    q = np.asarray(rec.output_Q, dtype=float)
    peak = float(np.nanmax(q)) if q.size else 0.0
    peak_idx = int(np.nanargmax(q)) if q.size else 0
    volume = float(np.nansum(q)) if q.size else 0.0
    return {
        "forecast_id": rec.forecast_id,
        "event_id": rec.event_id,
        "plan_version": rec.plan_version,
        "issued": rec.status == "issued",
        "peak_flow": round(peak, 2),
        "peak_time_step": peak_idx,
        "total_volume": round(volume, 2),
        "metrics": rec.metrics,
    }


@router.post("/{forecast_id}/issue")
def issue_product(forecast_id: str, req: IssueRequest, db: Session = Depends(get_db)):
    rec = repo.get_forecast(db, forecast_id)
    if not rec:
        raise HTTPException(status_code=404, detail="预报记录不存在")

    rec.status = "issued"
    repo.add_audit(db, "product", forecast_id, "issue",
                   {"reviewer": req.reviewer, "remark": req.remark})
    db.commit()
    return _product_payload(rec)


@router.get("")
def list_products(db: Session = Depends(get_db)):
    recs = [r for r in repo.list_forecasts(db) if r.status == "issued"]
    return [_product_payload(r) for r in recs]


@router.get("/{forecast_id}")
def get_product(forecast_id: str, db: Session = Depends(get_db)):
    rec = repo.get_forecast(db, forecast_id)
    if not rec:
        raise HTTPException(status_code=404, detail="预报记录不存在")
    return _product_payload(rec)
