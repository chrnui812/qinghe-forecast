"""UC5 方案管理（M4 参数集版本化、增删与切换）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db import repository as repo
from ...model import XAJParams
from ...services.plans import activate_plan, create_plan_from_params, delete_plan
from ..deps import get_db
from ..schemas import PlanCreateRequest, PlanResponse

router = APIRouter(prefix="/api/plans", tags=["UC5 方案管理"])


@router.post("", response_model=PlanResponse)
def create_plan(req: PlanCreateRequest, db: Session = Depends(get_db)):
    params = XAJParams()
    if req.params:
        for k, v in req.params.items():
            if hasattr(params, k):
                setattr(params, k, float(v))
    plan = create_plan_from_params(db, req.name, params, req.description, activate=req.activate)
    db.commit()
    return PlanResponse(
        id=plan.id, name=plan.name, version=plan.version,
        is_active=plan.is_active, params=plan.params, description=plan.description,
    )


@router.get("", response_model=list[PlanResponse])
def list_plans(db: Session = Depends(get_db)):
    return [
        PlanResponse(
            id=p.id, name=p.name, version=p.version,
            is_active=p.is_active, params=p.params, description=p.description,
        )
        for p in repo.list_plans(db)
    ]


@router.post("/{plan_id}/activate")
def activate(plan_id: int, db: Session = Depends(get_db)):
    plan = activate_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="方案不存在")
    db.commit()
    return {"activated": plan_id, "name": plan.name, "version": plan.version}


@router.delete("/{plan_id}")
def remove_plan(plan_id: int, db: Session = Depends(get_db)):
    ok = delete_plan(db, plan_id)
    if not ok:
        raise HTTPException(status_code=404, detail="方案不存在")
    db.commit()
    return {"deleted": plan_id}
