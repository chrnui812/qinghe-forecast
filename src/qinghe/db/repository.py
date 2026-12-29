"""数据访问仓库（CRUD）。"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Alert, AuditLog, FloodEventRecord, ForecastRecord, Plan


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------- 洪水场次 ---------------- #
def save_event(session: Session, rec: FloodEventRecord) -> FloodEventRecord:
    existing = session.scalar(select(FloodEventRecord).where(FloodEventRecord.event_id == rec.event_id))
    if existing:
        for k in ("purpose", "start_time", "area_km2", "P", "EM", "Q", "stations", "state0", "qc_report"):
            setattr(existing, k, getattr(rec, k))
        session.add(existing)
        return existing
    session.add(rec)
    return rec


def get_event(session: Session, event_id: str) -> FloodEventRecord | None:
    return session.scalar(select(FloodEventRecord).where(FloodEventRecord.event_id == event_id))


def list_events(session: Session) -> list[FloodEventRecord]:
    return list(session.scalars(select(FloodEventRecord).order_by(FloodEventRecord.event_id)))


# ---------------- 方案 ---------------- #
def create_plan(session: Session, name: str, params: dict, description: str = "") -> Plan:
    latest = session.scalar(select(Plan).where(Plan.name == name).order_by(Plan.version.desc()))
    version = (latest.version + 1) if latest else 1
    plan = Plan(name=name, version=version, params=params, description=description, is_active=False)
    session.add(plan)
    return plan


def list_plans(session: Session) -> list[Plan]:
    return list(session.scalars(select(Plan).order_by(Plan.name, Plan.version.desc())))


def get_plan(session: Session, plan_id: int) -> Plan | None:
    return session.get(Plan, plan_id)


def get_active_plan(session: Session) -> Plan | None:
    return session.scalar(select(Plan).where(Plan.is_active == True).order_by(Plan.version.desc()))  # noqa: E712


def set_active_plan(session: Session, plan_id: int) -> Plan | None:
    plan = get_plan(session, plan_id)
    if not plan:
        return None
    for p in list_plans(session):
        p.is_active = p.id == plan_id
        session.add(p)
    return plan


def delete_plan(session: Session, plan_id: int) -> bool:
    plan = get_plan(session, plan_id)
    if not plan:
        return False
    session.delete(plan)
    return True


# ---------------- 预报记录 ---------------- #
def save_forecast(session: Session, rec: ForecastRecord) -> ForecastRecord:
    session.add(rec)
    return rec


def get_forecast(session: Session, forecast_id: str) -> ForecastRecord | None:
    return session.scalar(select(ForecastRecord).where(ForecastRecord.forecast_id == forecast_id))


def list_forecasts(session: Session, event_id: str | None = None) -> list[ForecastRecord]:
    stmt = select(ForecastRecord).order_by(ForecastRecord.created_at.desc())
    if event_id:
        stmt = stmt.where(ForecastRecord.event_id == event_id)
    return list(session.scalars(stmt))


# ---------------- 预警 ---------------- #
def save_alert(session: Session, alert: Alert) -> Alert:
    session.add(alert)
    return alert


def list_alerts(session: Session, event_id: str | None = None) -> list[Alert]:
    stmt = select(Alert).order_by(Alert.created_at.desc())
    if event_id:
        stmt = stmt.where(Alert.event_id == event_id)
    return list(session.scalars(stmt))


# ---------------- 留痕 ---------------- #
def add_audit(session: Session, entity_type: str, entity_id: str, action: str, detail: dict | None = None) -> AuditLog:
    log = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        detail=detail or {},
    )
    session.add(log)
    return log


def list_audits(session: Session, entity_id: str | None = None) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    return list(session.scalars(stmt))
