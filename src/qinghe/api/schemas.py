"""API 请求/响应模型。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# ---------------- UC1 数据入库 ----------------
class ImportDataRequest(BaseModel):
    source_dir: str = Field(description="数据包目录（data/raw 或自定义路径）")


class EventBrief(BaseModel):
    event_id: str
    purpose: str = "率定"
    length: int
    qc_report: Optional[dict] = None


# ---------------- UC2 预报 ----------------
class ForecastRequest(BaseModel):
    event_id: str
    plan_id: Optional[int] = None
    warning_level: Optional[float] = None
    do_ensemble: bool = True


class ForecastResponse(BaseModel):
    forecast_id: str
    event_id: str
    status: str
    metrics: Optional[dict] = None
    alert: Optional[dict] = None
    output_Q: list[float]
    obs_Q: list[float]
    ensemble: Optional[dict] = None


# ---------------- UC4 产品签发 ----------------
class IssueRequest(BaseModel):
    reviewer: str = ""
    remark: str = ""


# ---------------- UC5 方案管理 ----------------
class PlanCreateRequest(BaseModel):
    name: str
    description: str = ""
    params: Optional[dict] = None
    activate: bool = False


class PlanResponse(BaseModel):
    id: int
    name: str
    version: int
    is_active: bool
    params: dict
    description: Optional[str] = None
