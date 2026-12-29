"""洪水预报精度评价指标。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Metrics:
    nse: float        # 纳什效率系数（确定性系数 DC）
    rmse: float       # 均方根误差
    mae: float        # 平均绝对误差
    r: float          # 相关系数
    bias: float       # 平均偏差（模拟 - 实测）
    volume_error: float   # 水量平衡误差（相对，%）
    peak_error: float     # 峰现流量误差（相对，%）
    peak_time_error: int  # 峰现时间误差（时段数，模拟滞后为正）

    def summary(self) -> dict:
        return {
            "NSE": round(self.nse, 4),
            "RMSE": round(self.rmse, 4),
            "MAE": round(self.mae, 4),
            "R": round(self.r, 4),
            "Bias": round(self.bias, 4),
            "VolumeError%": round(self.volume_error, 2),
            "PeakError%": round(self.peak_error, 2),
            "PeakTimeError": self.peak_time_error,
        }


def evaluate(observed: np.ndarray, simulated: np.ndarray) -> Metrics:
    """计算评价指标。

    observed / simulated：长度一致的流量序列（可含 NaN，自动对齐有效段）。
    """
    obs = np.asarray(observed, dtype=float)
    sim = np.asarray(simulated, dtype=float)
    mask = ~np.isnan(obs) & ~np.isnan(sim)
    o = obs[mask]
    s = sim[mask]
    if o.size == 0:
        return Metrics(np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, 0)

    # NSE（DC）
    denom = ((o - o.mean()) ** 2).sum()
    nse = 1.0 - ((o - s) ** 2).sum() / denom if denom > 0 else np.nan

    rmse = float(np.sqrt(((o - s) ** 2).mean()))
    mae = float(np.abs(o - s).mean())

    r = float(np.corrcoef(o, s)[0, 1]) if o.size > 1 and np.std(o) > 0 and np.std(s) > 0 else np.nan

    bias = float(s.mean() - o.mean())

    # 水量平衡误差
    vol_err = float((s.sum() - o.sum()) / o.sum() * 100.0) if o.sum() > 0 else np.nan

    # 峰现流量与峰现时间误差
    peak_err = float((s.max() - o.max()) / o.max() * 100.0) if o.max() > 0 else np.nan
    peak_time_err = int(np.argmax(s) - np.argmax(o))

    return Metrics(nse, rmse, mae, r, bias, vol_err, peak_err, peak_time_err)


def nse(observed: np.ndarray, simulated: np.ndarray) -> float:
    """仅返回纳什效率系数（率定目标函数）。"""
    return evaluate(observed, simulated).nse
