"""M2 定时起报：后台定时调度预报任务。

按固定间隔自动对最新场次执行一次预报（用当前激活方案），
结果入库并留痕。间隔通过 QINGHE_SCHEDULE_HOURS 配置（0 表示禁用）。
"""

from __future__ import annotations

import asyncio
import logging

from ..data.schema import FloodEvent, Scenario
from ..db import repository as repo
from ..db.database import get_session
from .forecast import ForecastService
from .plans import get_active_params

log = logging.getLogger("qinghe.scheduler")


def run_scheduled_forecast(state) -> dict | None:
    """执行一次定时预报（对最新场次，用激活方案），返回摘要。"""
    with get_session() as db:
        events = repo.list_events(db)
        if not events:
            return None
        rec = events[-1]  # 最新入库场次
        ev = FloodEvent(
            event_id=rec.event_id, purpose=rec.purpose, start_time=rec.start_time,
            P=rec.P, EM=rec.EM, Q=rec.Q,
            stations=rec.stations or {}, state0=rec.state0 or {},
        )
        params = get_active_params(db)
        scenarios = [Scenario(**s) for s in getattr(state, "scenarios", [])]
        plan = repo.get_active_plan(db)

        svc = ForecastService(area_km2=state.area_km2, dt_hours=state.dt_hours)
        out = svc.execute(
            ev, params,
            warning_level=getattr(state, "warning_level", None),
            guarantee_level=getattr(state, "guarantee_level", None),
            scenarios=scenarios,
        )
        svc.persist(db, out, plan_id=plan.id if plan else None,
                    plan_version=plan.version if plan else None)
        db.commit()
        return {
            "forecast_id": out.forecast_id,
            "event_id": ev.event_id,
            "alert": out.alert.level if out.alert.triggered else None,
        }


async def scheduled_loop(state, interval_hours: float, stop_event: asyncio.Event) -> None:
    """定时起报循环：每隔 interval_hours 小时执行一次。"""
    log.info("定时起报已启动，间隔 %.1f 小时", interval_hours)
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_hours * 3600)
            break  # 收到停止信号
        except asyncio.TimeoutError:
            try:
                result = run_scheduled_forecast(state)
                log.info("[定时起报] %s", result)
            except Exception as exc:  # 单次失败不中断调度
                log.error("[定时起报] 失败: %s", exc)
