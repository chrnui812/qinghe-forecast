"""M2 预警推送：超警自动判别 + 消息通知（对齐官方警戒/保证两级）。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class AlertDecision:
    triggered: bool
    level: str            # info / warning / critical
    peak_value: float
    peak_index: int
    message: str


def check_alert(
    forecast_Q: list[float] | np.ndarray,
    warning_level: float | None,
    guarantee_level: float | None = None,
    info_ratio: float = 0.8,
) -> AlertDecision:
    """判别预报过程是否超警。

    - critical : 峰现流量 ≥ 保证流量（保证水位相应流量）
    - warning  : 峰现流量 ≥ 警戒流量
    - info     : 峰现流量 ≥ info_ratio × 警戒流量（接近警戒）
    """
    Q = np.asarray(forecast_Q, dtype=float)
    peak = float(np.nanmax(Q)) if Q.size else 0.0
    peak_idx = int(np.nanargmax(Q)) if Q.size else 0

    if warning_level is None or warning_level <= 0:
        return AlertDecision(False, "info", peak, peak_idx, "")

    if guarantee_level is not None and guarantee_level > 0 and peak >= guarantee_level:
        level = "critical"
        msg = f"危急：预报洪峰 {peak:.1f} m³/s 达到/超过保证流量 {guarantee_level:.1f} m³/s"
    elif peak >= warning_level:
        level = "warning"
        msg = f"超警：预报洪峰 {peak:.1f} m³/s 超过警戒流量 {warning_level:.1f} m³/s"
    elif peak >= info_ratio * warning_level:
        level = "info"
        msg = f"预警：预报洪峰 {peak:.1f} m³/s 接近警戒流量 {warning_level:.1f} m³/s"
    else:
        return AlertDecision(False, "info", peak, peak_idx, "")

    return AlertDecision(True, level, peak, peak_idx, msg)
