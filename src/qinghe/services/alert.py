"""M2 预警推送：超警自动判别 + 消息通知。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class AlertDecision:
    triggered: bool
    level: str            # info / warning / critical
    peak_value: float
    peak_index: int
    threshold: float | None
    message: str


def check_alert(
    forecast_Q: list[float] | np.ndarray,
    warning_level: float | None,
    levels: tuple[float, float] | None = None,
) -> AlertDecision:
    """判别预报过程是否超警。

    levels = (info_ratio, critical_ratio)，默认 (0.8, 1.5)：
      - info     : peak >= info_ratio * threshold
      - warning  : peak >= threshold
      - critical : peak >= critical_ratio * threshold
    """
    Q = np.asarray(forecast_Q, dtype=float)
    peak = float(np.nanmax(Q)) if Q.size else 0.0
    peak_idx = int(np.nanargmax(Q)) if Q.size else 0

    if warning_level is None or warning_level <= 0:
        return AlertDecision(False, "info", peak, peak_idx, warning_level, "")

    r_info, r_crit = levels or (0.8, 1.5)
    if peak >= r_crit * warning_level:
        level = "critical"
        msg = f"超警：预报洪峰 {peak:.1f} m³/s 达危急等级（≥ {r_crit:.1f}× 警戒 {warning_level:.1f}）"
    elif peak >= warning_level:
        level = "warning"
        msg = f"超警：预报洪峰 {peak:.1f} m³/s 超过警戒流量 {warning_level:.1f} m³/s"
    elif peak >= r_info * warning_level:
        level = "info"
        msg = f"预警：预报洪峰 {peak:.1f} m³/s 接近警戒流量 {warning_level:.1f} m³/s"
    else:
        return AlertDecision(False, "info", peak, peak_idx, warning_level, "")

    return AlertDecision(True, level, peak, peak_idx, warning_level, msg)
