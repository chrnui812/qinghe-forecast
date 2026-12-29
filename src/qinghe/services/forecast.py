"""M2 预报流水线：定时起报 → 调用模型服务 → 产出过程线。

一次完整预报 = 实时校正 + 模型演算 + 集合预报（情景）+ 预警判别。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

import numpy as np
from sqlalchemy.orm import Session

from ..calibration.metrics import evaluate, Metrics
from ..data.schema import FloodEvent, Scenario
from ..db import repository as repo
from ..db.models import Alert, ForecastRecord
from ..model import XinAnJiang, XAJParams, XAJState
from .alert import AlertDecision, check_alert
from .correction import rolling_state_correction
from .ensemble import EnsembleResult, scenario_ensemble


@dataclass
class ForecastOutput:
    forecast_id: str
    event_id: str
    params: XAJParams
    Q: np.ndarray
    QS: np.ndarray
    QI: np.ndarray
    QG: np.ndarray
    obs_Q: np.ndarray
    metrics: Metrics
    ensemble: EnsembleResult | None
    alert: AlertDecision
    state: XAJState
    initial_state: XAJState
    corrected: bool = False
    warnings: list[str] = field(default_factory=list)


class ForecastService:
    """预报流水线服务。"""

    def __init__(self, area_km2: float, dt_hours: float = 6.0,
                 do_ensemble: bool = True):
        self.area = area_km2
        self.dt = dt_hours
        self.do_ensemble = do_ensemble

    def execute(
        self,
        event: FloodEvent,
        params: XAJParams,
        warning_level: float | None = None,
        guarantee_level: float | None = None,
        scenarios: list[Scenario] | None = None,
        obs_window: int = 10,
    ) -> ForecastOutput:
        """执行一次预报。"""
        model = XinAnJiang(params, area_km2=self.area, dt_hours=self.dt)
        state0 = XAJState.from_dict(event.state0) if event.state0 else XAJState()
        corrected = False
        warnings: list[str] = []

        Q_obs = np.asarray(event.Q, dtype=float)

        # 有实测流量时做实时校正
        if np.any(~np.isnan(Q_obs)):
            try:
                state0 = rolling_state_correction(model, event.P, event.EM, event.Q,
                                                  state0, window=obs_window)
                corrected = True
            except Exception as exc:
                warnings.append(f"实时校正失败: {exc}")

        result = model.run(event.P, event.EM, state0=state0)

        # 集合预报（官方 15 情景）
        ens = None
        if self.do_ensemble and scenarios:
            ens = scenario_ensemble(event, scenarios, params, self.area, self.dt)

        alert = check_alert(result.Q, warning_level, guarantee_level)
        metrics = evaluate(Q_obs, result.Q)

        return ForecastOutput(
            forecast_id=uuid.uuid4().hex[:12],
            event_id=event.event_id,
            params=params,
            Q=result.Q,
            QS=result.QS,
            QI=result.QI,
            QG=result.QG,
            obs_Q=Q_obs,
            metrics=metrics,
            ensemble=ens,
            alert=alert,
            state=result.state,
            initial_state=state0,
            corrected=corrected,
            warnings=warnings,
        )

    def persist(self, session: Session, out: ForecastOutput,
                plan_id: int | None = None, plan_version: int | None = None) -> ForecastRecord:
        """将预报结果与留痕快照写入数据库。"""
        rec = ForecastRecord(
            forecast_id=out.forecast_id,
            event_id=out.event_id,
            plan_id=plan_id,
            plan_version=plan_version,
            params_snapshot=out.params.to_dict(),
            input_snapshot={"corrected": out.corrected},
            output_Q=[float(x) for x in out.Q],
            obs_Q=[None if np.isnan(x) else float(x) for x in out.obs_Q],
            metrics=out.metrics.summary(),
            state_snapshot=out.initial_state.to_list(),
            ensemble=(
                [[float(y) for y in m] for m in out.ensemble.members]
                if out.ensemble else None
            ),
            correction_applied=out.corrected,
            status="issued" if out.alert.triggered else "success",
        )
        repo.save_forecast(session, rec)

        if out.alert.triggered:
            session.add(Alert(
                forecast_id=out.forecast_id,
                event_id=out.event_id,
                level=out.alert.level,
                message=out.alert.message,
                peak_value=out.alert.peak_value,
            ))

        repo.add_audit(session, "forecast", out.forecast_id, "run",
                       {"event_id": out.event_id, "plan_id": plan_id,
                        "corrected": out.corrected, "alert": out.alert.level})
        session.flush()
        return rec
