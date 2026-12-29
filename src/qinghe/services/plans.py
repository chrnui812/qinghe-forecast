"""M4 方案管理：参数集版本化、方案增删与切换。"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..db import repository as repo
from ..db.models import Plan
from ..model import XAJParams


def _plan_to_params(plan: Plan) -> XAJParams:
    p = XAJParams()
    for k, v in plan.params.items():
        if hasattr(p, k):
            setattr(p, k, v)
    return p


def create_plan_from_params(
    session: Session,
    name: str,
    params: XAJParams,
    description: str = "",
    activate: bool = False,
) -> Plan:
    plan = repo.create_plan(session, name, params.to_dict(), description)
    if activate:
        for p in repo.list_plans(session):
            p.is_active = p.id == plan.id
            session.add(p)
        plan.is_active = True
    repo.add_audit(session, "plan", str(plan.id), "create",
                   {"name": name, "version": plan.version})
    session.flush()
    return plan


def activate_plan(session: Session, plan_id: int) -> Plan | None:
    plan = repo.set_active_plan(session, plan_id)
    if plan:
        repo.add_audit(session, "plan", str(plan.id), "update", {"activate": True})
        session.flush()
    return plan


def delete_plan(session: Session, plan_id: int) -> bool:
    ok = repo.delete_plan(session, plan_id)
    if ok:
        repo.add_audit(session, "plan", str(plan_id), "delete", {})
        session.flush()
    return ok


def get_active_params(session: Session) -> XAJParams:
    plan = repo.get_active_plan(session)
    if plan is None:
        return XAJParams()
    return _plan_to_params(plan)
