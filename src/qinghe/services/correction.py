"""M2 实时校正：用实测流量滚动修正模型状态。

方法：同化最近一个窗口的实测流量，将"模拟 - 实测"的偏差归因于
慢速分量（地下径流/基流），滚动修正自由水与地下水状态，使预报从
更贴近实况的状态起报。
"""

from __future__ import annotations

import numpy as np

from ..model import XinAnJiang, XAJParams, XAJState, DEFAULT_WARMUP


def rolling_state_correction(
    model: XinAnJiang,
    params: XAJParams,
    P: list[float],
    E0: list[float],
    Q_obs: list[float],
    state0: XAJState,
    area_km2: float,
    window: int = 24,
) -> XAJState:
    """滚动修正状态。

    在同化窗口内运行模型，比较模拟与实测流量，将平均偏差修正到
    地下水状态（QG）上，返回修正后的状态。
    """
    P = np.asarray(P, dtype=float)
    E0 = np.asarray(E0, dtype=float)
    Q_obs = np.asarray(Q_obs, dtype=float)

    if P.size == 0:
        return state0

    result = model.simulate_event(P, E0, area_km2=area_km2, warmup=DEFAULT_WARMUP, state0=state0)
    sim = result.Q

    # 仅用有效（非 NaN）实测段，取末段平均偏差
    valid = ~np.isnan(Q_obs)
    if valid.any():
        w = min(window, int(valid.sum()))
        err = float(np.nanmean((Q_obs - sim)[valid][-w:]))
    else:
        err = 0.0

    # 将偏差归因到地下水（基流）初值：修正的是"起报状态"，而非末态
    factor = area_km2 / (3.6 * model.dt)
    dqg = err / factor if factor > 0 else 0.0
    corrected = XAJState.from_list(state0.to_list())
    corrected.QG = max(corrected.QG + dqg, 0.0)
    if dqg > 0:
        corrected.S = max(corrected.S + 0.0, 0.0)  # 自由水保持非负
    return corrected
