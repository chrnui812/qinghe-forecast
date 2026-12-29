"""UC1 数据入库与质控（M1）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...data.loader import load_data_package
from ...data.quality import quality_control
from ...db import repository as repo
from ...db.models import FloodEventRecord
from ..deps import get_db
from ..schemas import EventBrief, ImportDataRequest

router = APIRouter(prefix="/api/data", tags=["UC1 数据入库"])


def apply_basin_state(state, pkg) -> None:
    """把流域信息写入 app.state。"""
    state.area_km2 = pkg.basin.area_km2
    state.dt_hours = pkg.basin.dt_hours
    state.warning_level = pkg.basin.warning_level
    state.guarantee_level = pkg.basin.guarantee_level
    state.scenarios = [s.model_dump() for s in pkg.scenarios]


def import_package(db: Session, source_dir: str):
    """加载数据包并入库（质控后）。返回 (pkg, imported_count, qc_summary)。"""
    pkg = load_data_package(source_dir)
    imported = 0
    qc_summary = []
    for ev in pkg.events:
        cleaned, report = quality_control(ev)
        rec = FloodEventRecord(
            event_id=ev.event_id,
            purpose=ev.purpose,
            start_time=ev.start_time,
            area_km2=pkg.basin.area_km2,
            P=ev.P, EM=ev.EM, Q=ev.Q,
            stations=ev.stations or None,
            state0=ev.state0 or None,
            qc_report={
                "n_total": report.n_total,
                "n_missing": report.n_missing,
                "n_anomaly": report.n_anomaly,
                "passed": report.passed,
            },
        )
        repo.save_event(db, rec)
        imported += 1
        qc_summary.append({
            "event_id": ev.event_id, "purpose": ev.purpose,
            "length": ev.length, "qc_report": rec.qc_report,
        })

    repo.add_audit(db, "data", "package", "import", {"events": imported})
    db.commit()
    return pkg, imported, qc_summary


@router.post("/import")
def import_data(req: ImportDataRequest, request: Request, db: Session = Depends(get_db)):
    """加载官方数据包并入库（质控后）。"""
    try:
        pkg, imported, qc_summary = import_package(db, req.source_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"数据包加载失败: {exc}")

    apply_basin_state(request.app.state, pkg)
    return {
        "imported": imported,
        "basin": {"name": pkg.basin.name, "area_km2": pkg.basin.area_km2,
                  "dt_hours": pkg.basin.dt_hours,
                  "warning_level": pkg.basin.warning_level,
                  "guarantee_level": pkg.basin.guarantee_level},
        "scenarios": len(pkg.scenarios),
        "events": qc_summary,
    }


@router.get("/events", response_model=list[EventBrief])
def list_events(db: Session = Depends(get_db)):
    recs = repo.list_events(db)
    return [EventBrief(event_id=r.event_id, purpose=r.purpose,
                       length=len(r.P or []), qc_report=r.qc_report) for r in recs]


@router.get("/events/{event_id}")
def get_event(event_id: str, db: Session = Depends(get_db)):
    rec = repo.get_event(db, event_id)
    if not rec:
        raise HTTPException(status_code=404, detail="场次不存在")
    return {
        "event_id": rec.event_id, "purpose": rec.purpose,
        "start_time": rec.start_time, "area_km2": rec.area_km2,
        "P": rec.P, "EM": rec.EM, "Q": rec.Q,
        "state0": rec.state0, "qc_report": rec.qc_report,
    }
