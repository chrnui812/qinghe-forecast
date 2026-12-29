"""M3 结果管理：预报列表查询、过程线对比。"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..db import repository as repo
from ..db.models import FloodEventRecord, ForecastRecord


def list_forecasts(
    session: Session,
    event_id: str | None = None,
    limit: int = 100,
) -> list[ForecastRecord]:
    return repo.list_forecasts(session, event_id=event_id)[:limit]


def get_forecast(session: Session, forecast_id: str) -> ForecastRecord | None:
    return repo.get_forecast(session, forecast_id)


def get_event_series(session: Session, event_id: str) -> FloodEventRecord | None:
    return repo.get_event(session, event_id)


def forecast_summary(rec: ForecastRecord) -> dict:
    """将预报记录转换为对外摘要（不含原始大数组）。"""
    return {
        "forecast_id": rec.forecast_id,
        "event_id": rec.event_id,
        "plan_id": rec.plan_id,
        "plan_version": rec.plan_version,
        "status": rec.status,
        "correction_applied": rec.correction_applied,
        "metrics": rec.metrics,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }


def forecast_detail(rec: ForecastRecord) -> dict:
    """预报详情（含流量过程）。"""
    d = forecast_summary(rec)
    d.update({
        "output_Q": rec.output_Q,
        "obs_Q": rec.obs_Q,
        "params": rec.params_snapshot,
        "ensemble": rec.ensemble,
    })
    return d
