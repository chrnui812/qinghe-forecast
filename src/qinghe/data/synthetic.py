"""合成数据生成器。

用一组"真实"参数正向驱动新安江模型，生成自洽的降水/蒸散发/流量序列，
用于：在没有真实数据包时跑通全流程、CI、以及黄金数据集（可复现）。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..model import XinAnJiang, XAJParams, DEFAULT_WARMUP

# 生成数据用的"真实"参数
TRUE_PARAMS = XAJParams(
    K=1.0, WUM=20.0, WLM=80.0, WDM=40.0, C=0.16, B=0.3, IM=0.01,
    SM=30.0, EX=1.5, KI=0.30, KG=0.35, CI=0.85, CG=0.99,
    N=2.0, NK=3.0, KE=0.0, XE=0.3,
)


def _storm_hyetograph(n: int, start: int, duration: int, total_mm: float, rng) -> np.ndarray:
    """生成一场三角形/平滑形状的雨量过程（mm/时段）。"""
    p = np.zeros(n)
    duration = min(duration, n - start)
    if duration <= 0 or total_mm <= 0:
        return p
    t = np.arange(duration)
    # 用正弦形状，峰值靠前
    shape = np.sin(np.pi * t / duration) ** 1.5
    shape = shape / shape.sum()
    p[start:start + duration] = total_mm * shape
    return p


def generate_events(
    n_calib: int = 8,
    n_valid: int = 1,
    event_len: int = 240,
    warmup_len: int = DEFAULT_WARMUP,
    area_km2: float = 1240.0,
    dt_hours: float = 1.0,
    seed: int = 42,
    noise: float = 0.03,
    params: XAJParams | None = None,
) -> tuple[list[dict], dict]:
    """生成标定 + 检验洪水场次。

    返回 (events, basin) 两个字典（与数据包文件格式一致）。
    """
    rng = np.random.default_rng(seed)
    params = params or TRUE_PARAMS
    model = XinAnJiang(params, dt_hours=dt_hours)

    events: list[dict] = []

    def make_event(idx: int) -> dict:
        # 降水
        P_event = np.zeros(event_len)
        n_storms = int(rng.integers(1, 3))
        for _ in range(n_storms):
            start = int(rng.integers(0, max(event_len - 24, 1)))
            duration = int(rng.integers(24, 72))
            total = float(rng.uniform(60.0, 180.0))
            P_event += _storm_hyetograph(event_len, start, duration, total, rng)
        P_event = np.clip(P_event, 0.0, None)

        # 蒸散发能力（小幅日波动）
        base_e0 = float(rng.uniform(0.05, 0.15))
        E0_event = base_e0 + 0.05 * np.sin(np.arange(event_len) / 12.0 * np.pi)

        # 预热 + 事件连续模拟（与率定/预报统一初始状态口径）
        result = model.simulate_event(P_event, E0_event, area_km2=area_km2, warmup=warmup_len)
        Q_event = result.Q

        # 叠加观测噪声
        if noise > 0:
            Q_event = Q_event * (1.0 + rng.normal(0, noise, event_len))

        return {
            "event_id": f"E{idx:03d}",
            "start_time": None,
            "P": [round(float(x), 3) for x in P_event],
            "E0": [round(float(x), 4) for x in E0_event],
            "Q": [round(float(x), 3) for x in Q_event],
        }

    for i in range(n_calib + n_valid):
        events.append(make_event(i + 1))

    # 预警阈值取所有场次峰值流量的中位数附近
    peak = np.percentile([max(e["Q"]) for e in events], 60)
    basin = {
        "name": "青河流域（合成）",
        "area_km2": area_km2,
        "dt_hours": dt_hours,
        "warning_level": round(float(peak), 2),
        "params": params.to_dict(),
    }
    return events, basin


def write_package(out_dir: str | Path, events: list[dict], basin: dict) -> Path:
    """按数据包格式写出合成数据。"""
    out = Path(out_dir)
    (out / "events").mkdir(parents=True, exist_ok=True)
    (out / "basin.json").write_text(
        json.dumps(basin, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for ev in events:
        (out / "events" / f"{ev['event_id']}.json").write_text(
            json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return out
