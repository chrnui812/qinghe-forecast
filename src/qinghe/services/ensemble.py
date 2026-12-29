"""M2 集合预报：多情景并行 + 置信区间（对齐官方 15 情景）。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..data.schema import FloodEvent, Scenario
from ..model import XinAnJiang, XAJParams, XAJState


@dataclass
class EnsembleResult:
    members: list[np.ndarray]      # 各成员预报流量过程
    Q_mean: np.ndarray             # 集合平均
    Q_low: np.ndarray              # 下分位（5%）
    Q_high: np.ndarray             # 上分位（95%）


def _shift_series(x, shift: int) -> np.ndarray:
    """雨型时移：负值前移、正值后移，空出时段补 0。"""
    x = np.asarray(x, dtype=float)
    n = x.size
    out = np.zeros(n)
    if shift > 0:
        out[shift:] = x[: n - shift]
    elif shift < 0:
        out[: n + shift] = x[-shift:]
    else:
        out[:] = x
    return out


def scenario_ensemble(
    base_event: FloodEvent,
    scenarios: list[Scenario],
    params: XAJParams,
    area_km2: float,
    dt_hours: float = 6.0,
) -> EnsembleResult:
    """基于官方集合预报情景（降雨缩放 × 雨型时移）生成集合。"""
    state0 = XAJState.from_dict(base_event.state0) if base_event.state0 else XAJState()
    members: list[np.ndarray] = []

    for sc in scenarios:
        P = _shift_series(np.asarray(base_event.P, float) * sc.scale, sc.shift)
        model = XinAnJiang(params, area_km2=area_km2, dt_hours=dt_hours)
        r = model.run(P, base_event.EM, state0=state0)
        members.append(r.Q)

    stack = np.vstack(members)
    return EnsembleResult(
        members=members,
        Q_mean=stack.mean(axis=0),
        Q_low=np.percentile(stack, 5, axis=0),
        Q_high=np.percentile(stack, 95, axis=0),
    )
