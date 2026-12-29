"""M1 数据质控（对齐官方 data_validator 的缺测/负值/乱序三类检查）。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .schema import FloodEvent

MISSING_MARK = -999.0  # 水文行业惯用缺测标记


@dataclass
class QCReport:
    event_id: str
    n_total: int
    n_missing: int
    n_anomaly: int
    missing_indices: list[int] = field(default_factory=list)
    anomaly_indices: list[int] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.n_missing + self.n_anomaly == 0


def _is_missing(x: float) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x)) or x == MISSING_MARK


def check_time_order(times, dt_hours: float) -> list[str]:
    """检查时间序列是否严格以 dt_hours 递增（乱序/间隔错误）。"""
    issues: list[str] = []
    t = pd_to_datetime_list(times)
    for i in range(1, len(t)):
        diff = (t[i] - t[i - 1]).total_seconds() / 3600.0
        if diff <= 0:
            issues.append(f"乱序 | 第{i + 1}时段 | 时间回退")
        elif abs(diff - dt_hours) > 1e-6:
            issues.append(f"乱序 | 第{i + 1}时段 | 间隔 {diff:g}h，应为 {dt_hours}h")
    return issues


def pd_to_datetime_list(times):
    import pandas as pd
    return list(pd.to_datetime(times))


def quality_control(event: FloodEvent, precip_max: float = 200.0) -> tuple[FloodEvent, QCReport]:
    """对一场洪水做质控：缺测（含 -999）、负值、降水超阈值。"""
    n = event.length
    P = np.array(event.P, dtype=float)
    EM = np.array(event.EM, dtype=float)
    Q = np.array(event.Q, dtype=float)

    missing: list[int] = []
    anomaly: list[int] = []
    messages: list[str] = []

    def scan(arr, name):
        for i in range(n):
            if _is_missing(arr[i]):
                if i not in missing:
                    missing.append(i)
                arr[i] = np.nan
            elif arr[i] < 0:
                if i not in anomaly:
                    anomaly.append(i)
                messages.append(f"{name}[{i}]={arr[i]:.2f} 为负")
                arr[i] = np.nan

    scan(P, "P")
    scan(EM, "EM")
    scan(Q, "Q")

    # 降水超阈值
    for i in range(n):
        if not np.isnan(P[i]) and P[i] > precip_max:
            anomaly.append(i)
            messages.append(f"P[{i}]={P[i]:.2f} 超过阈值 {precip_max}")
            P[i] = np.nan

    cleaned = FloodEvent(
        event_id=event.event_id, purpose=event.purpose,
        start_time=event.start_time, end_time=event.end_time,
        P=[None if math.isnan(x) else float(x) for x in P],
        EM=[None if math.isnan(x) else float(x) for x in EM],
        Q=[None if math.isnan(x) else float(x) for x in Q],
        stations=event.stations, state0=event.state0,
    )

    report = QCReport(
        event_id=event.event_id, n_total=n,
        n_missing=len(missing), n_anomaly=len(set(anomaly)),
        missing_indices=sorted(missing),
        anomaly_indices=sorted(set(anomaly)),
        messages=messages,
    )
    return cleaned, report


def fill_missing(event: FloodEvent) -> FloodEvent:
    """缺测/异常（NaN）用线性插值填补，端部用最近值。"""
    def _fill(vals):
        x = np.array([np.nan if v is None else float(v) for v in vals], dtype=float)
        idx = np.arange(x.size)
        ok = ~np.isnan(x)
        if ok.all():
            return x.tolist()
        if not ok.any():
            return np.zeros_like(x).tolist()
        return np.interp(idx, idx[ok], x[ok]).tolist()

    return FloodEvent(
        event_id=event.event_id, purpose=event.purpose,
        start_time=event.start_time, end_time=event.end_time,
        P=_fill(event.P), EM=_fill(event.EM), Q=_fill(event.Q),
        stations=event.stations, state0=event.state0,
    )
