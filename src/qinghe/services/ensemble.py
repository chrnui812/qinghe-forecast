"""M2 集合预报：多情景并行 + 置信区间。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..model import XinAnJiang, XAJParams, XAJState, DEFAULT_WARMUP
from ..model.parameters import CALIBRATION_BOUNDS


@dataclass
class EnsembleResult:
    members: list[np.ndarray]      # 各成员预报流量过程
    Q_mean: np.ndarray             # 集合平均
    Q_low: np.ndarray              # 下分位（5%）
    Q_high: np.ndarray             # 上分位（95%）


def parameter_ensemble(
    params: XAJParams,
    P: list[float],
    E0: list[float],
    area_km2: float,
    dt_hours: float,
    state0: XAJState | None = None,
    n_members: int = 20,
    sigma: float = 0.15,
    seed: int = 0,
) -> EnsembleResult:
    """参数扰动集合预报。

    对活跃方案的率定参数按 ±sigma 相对扰动，并行运行 n_members 个成员，
    统计集合平均与 5%~95% 置信区间。
    """
    rng = np.random.default_rng(seed)
    names = list(CALIBRATION_BOUNDS.keys())
    members: list[np.ndarray] = []

    for _ in range(n_members):
        p = params.copy()
        for name in names:
            lo, hi = CALIBRATION_BOUNDS[name]
            base = getattr(p, name)
            noise = rng.normal(0.0, abs(base) * sigma)
            setattr(p, name, float(min(max(base + noise, lo), hi)))
        p.clip()
        model = XinAnJiang(p, dt_hours=dt_hours)
        r = model.simulate_event(P, E0, area_km2=area_km2, warmup=DEFAULT_WARMUP, state0=state0)
        members.append(r.Q)

    stack = np.vstack(members)
    Q_mean = stack.mean(axis=0)
    Q_low = np.percentile(stack, 5, axis=0)
    Q_high = np.percentile(stack, 95, axis=0)
    return EnsembleResult(members=members, Q_mean=Q_mean, Q_low=Q_low, Q_high=Q_high)
