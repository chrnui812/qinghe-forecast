"""模型率定：以历史洪水率定新安江模型参数（对齐官方口径）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from ..data.schema import FloodEvent
from ..model import XinAnJiang, XAJParams, XAJState, CALIBRATION_BOUNDS
from .metrics import evaluate, Metrics
from .sceua import sceua


PARAM_NAMES = list(CALIBRATION_BOUNDS.keys())


def _params_from_vector(vec: Sequence[float], base: XAJParams | None = None) -> XAJParams:
    """将率定向量（按 PARAM_NAMES 顺序）映射为 XAJParams。"""
    base = base or XAJParams()
    for name, val in zip(PARAM_NAMES, vec):
        setattr(base, name, float(val))
    base.clip()
    return base


def _state_from_event(event: FloodEvent) -> XAJState:
    return XAJState.from_dict(event.state0) if event.state0 else XAJState()


@dataclass
class EventRunResult:
    event_id: str
    sim_Q: np.ndarray
    obs_Q: np.ndarray
    metrics: Metrics


class Calibrator:
    """新安江模型率定器（初始状态取自事件 state0）。"""

    def __init__(self, basin_area_km2: float, dt_hours: float = 6.0):
        self.area = basin_area_km2
        self.dt = dt_hours

    def _objective_one(self, vec: np.ndarray, event: FloodEvent, params: XAJParams) -> float:
        params = _params_from_vector(vec, params)
        model = XinAnJiang(params, area_km2=self.area, dt_hours=self.dt)
        result = model.run(event.P, event.EM, state0=_state_from_event(event))
        obs = np.asarray(event.Q, dtype=float)
        m = evaluate(obs, result.Q)
        return -m.nse if np.isfinite(m.nse) else 1e9

    def calibrate(
        self,
        events: Sequence[FloodEvent],
        init_params: XAJParams | None = None,
        max_evals: int = 2000,
        seed: int = 0,
    ) -> tuple[XAJParams, dict[str, Metrics]]:
        """多场洪水联合率定（目标 = 各场 NSE 均值最大）。"""
        events = list(events)
        base = init_params or XAJParams()
        bounds = [CALIBRATION_BOUNDS[n] for n in PARAM_NAMES]

        def objective(vec: np.ndarray) -> float:
            total = 0.0
            for ev in events:
                total += self._objective_one(vec, ev, base)
            return total / len(events)

        res = sceua(objective, bounds, max_evals=max_evals, seed=seed)
        best = _params_from_vector(res.x, base)
        metrics = {ev.event_id: self.run_event(ev, best).metrics for ev in events}
        return best, metrics

    def run_event(self, event: FloodEvent, params: XAJParams) -> EventRunResult:
        """用给定参数运行一场洪水，返回模拟与评价。"""
        model = XinAnJiang(params, area_km2=self.area, dt_hours=self.dt)
        result = model.run(event.P, event.EM, state0=_state_from_event(event))
        obs = np.asarray(event.Q, dtype=float)
        return EventRunResult(
            event_id=event.event_id, sim_Q=result.Q, obs_Q=obs,
            metrics=evaluate(obs, result.Q),
        )


def sensitivity_analysis(
    events: Sequence[FloodEvent],
    params: XAJParams,
    area_km2: float,
    dt_hours: float = 6.0,
    frac: float = 0.15,
) -> dict[str, float]:
    """单参数敏感性分析（OAT）。"""
    base_nse = _mean_nse(events, params, area_km2, dt_hours)
    sens: dict[str, float] = {}
    for name in PARAM_NAMES:
        lo, hi = CALIBRATION_BOUNDS[name]
        base_val = getattr(params, name)
        deltas = []
        for direction in (+frac, -frac):
            p2 = params.copy()
            v = base_val * (1.0 + direction)
            setattr(p2, name, float(min(max(v, lo), hi)))
            deltas.append(abs(_mean_nse(events, p2, area_km2, dt_hours) - base_nse))
        sens[name] = float(np.mean(deltas))
    return dict(sorted(sens.items(), key=lambda kv: kv[1], reverse=True))


def _mean_nse(events, params, area_km2, dt_hours) -> float:
    model = XinAnJiang(params, area_km2=area_km2, dt_hours=dt_hours)
    vals = []
    for ev in events:
        r = model.run(ev.P, ev.EM, state0=_state_from_event(ev))
        vals.append(evaluate(np.asarray(ev.Q, dtype=float), r.Q).nse)
    return float(np.mean([v for v in vals if np.isfinite(v)]))
