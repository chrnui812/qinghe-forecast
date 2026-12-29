"""M2 实时校正：用实测流量滚动修正模型状态（基流修正）。

对齐官方口径：状态 QS/QI/QG 为 m³/s，直接同化实测流量，
将前段"模拟-实测"平均偏差归因到地下径流（基流）初值 QG。
"""

from __future__ import annotations

import numpy as np

from ..model import XinAnJiang, XAJParams, XAJState


def rolling_state_correction(
    model: XinAnJiang,
    P: list[float],
    EM: list[float],
    Q_obs: list[float],
    state0: XAJState,
    window: int = 10,
) -> XAJState:
    """滚动修正起报状态。

    在同化窗口内运行模型，比较模拟与实测流量，将平均偏差修正到
    地下水初始出流（QG，m³/s）上，返回修正后的状态。
    """
    P = np.asarray(P, dtype=float)
    EM = np.asarray(EM, dtype=float)
    Q_obs = np.asarray(Q_obs, dtype=float)

    if P.size == 0:
        return state0

    result = model.run(P, EM, state0=state0)
    sim = result.Q

    valid = ~np.isnan(Q_obs)
    if valid.any():
        w = min(window, int(valid.sum()))
        err = float(np.nanmean((Q_obs - sim)[valid][:w]))
    else:
        err = 0.0

    corrected = XAJState.from_list(state0.to_list())
    corrected.QG = max(corrected.QG + err, 0.0)
    return corrected
