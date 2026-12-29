"""M1 数据质控：缺测标记、异常检测与清洗。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .schema import FloodEvent


@dataclass
class QCReport:
    """质控报告。"""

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


@dataclass
class QCCheck:
    """单条质控结果。"""

    ok: bool
    category: str  # "missing" | "anomaly" | "ok"
    index: int
    field: str
    message: str = ""


def _is_missing(x: float) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def quality_control(
    event: FloodEvent,
    precip_max: float = 200.0,    # 降水异常阈值 mm/时段
    flow_max_ratio: float = 5.0,  # 流量突增阈值（相对前一时段倍数）
) -> tuple[FloodEvent, QCReport]:
    """对一场洪水做质控。

    - 缺测：P/E0/Q 任一为 NaN/None。
    - 异常：负值、降水超阈值、流量突增（相对前值倍数超限）。
    缺测与异常用 NaN 替换并返回标记。
    """
    n = event.length
    P = np.array(event.P, dtype=float)
    E0 = np.array(event.E0, dtype=float)
    Q = np.array(event.Q, dtype=float)

    missing: list[int] = []
    anomaly: list[int] = []
    messages: list[str] = []

    for i in range(n):
        row_missing = _is_missing(P[i]) or _is_missing(E0[i]) or _is_missing(Q[i])
        if row_missing:
            missing.append(i)
            P[i] = np.nan
            E0[i] = np.nan
            Q[i] = np.nan
            continue

        # 负值异常
        if P[i] < 0:
            anomaly.append(i)
            messages.append(f"P[{i}]={P[i]:.2f} 为负")
            P[i] = np.nan
        if E0[i] < 0:
            anomaly.append(i)
            messages.append(f"E0[{i}]={E0[i]:.2f} 为负")
            E0[i] = np.nan
        if Q[i] < 0:
            anomaly.append(i)
            messages.append(f"Q[{i}]={Q[i]:.2f} 为负")
            Q[i] = np.nan

        # 降水超阈值
        if P[i] > precip_max:
            anomaly.append(i)
            messages.append(f"P[{i}]={P[i]:.2f} 超过阈值 {precip_max}")
            P[i] = np.nan

        # 流量突增
        if i > 0 and not _is_missing(Q[i - 1]) and Q[i - 1] > 0:
            if Q[i] > Q[i - 1] * flow_max_ratio:
                anomaly.append(i)
                messages.append(f"Q[{i}]={Q[i]:.2f} 突增超过 {flow_max_ratio}x")
                Q[i] = np.nan

    cleaned = FloodEvent(
        event_id=event.event_id,
        start_time=event.start_time,
        P=[None if math.isnan(x) else float(x) for x in P],
        E0=[None if math.isnan(x) else float(x) for x in E0],
        Q=[None if math.isnan(x) else float(x) for x in Q],
    )

    report = QCReport(
        event_id=event.event_id,
        n_total=n,
        n_missing=len(missing),
        n_anomaly=len(set(anomaly)),
        missing_indices=missing,
        anomaly_indices=sorted(set(anomaly)),
        messages=messages,
    )
    return cleaned, report


def fill_missing(event: FloodEvent) -> FloodEvent:
    """缺测/异常（NaN）用线性插值填补，端部用最近值填充。

    仅用于模型计算，原始数据在入库时保留标记。
    """
    P = np.array([np.nan if v is None else float(v) for v in event.P], dtype=float)
    E0 = np.array([np.nan if v is None else float(v) for v in event.E0], dtype=float)
    Q = np.array([np.nan if v is None else float(v) for v in event.Q], dtype=float)

    def _fill(x: np.ndarray) -> np.ndarray:
        idx = np.arange(x.size)
        ok = ~np.isnan(x)
        if ok.all():
            return x
        if not ok.any():
            return np.zeros_like(x)
        return np.interp(idx, idx[ok], x[ok])

    return FloodEvent(
        event_id=event.event_id,
        start_time=event.start_time,
        P=_fill(P).tolist(),
        E0=_fill(E0).tolist(),
        Q=_fill(Q).tolist(),
    )
