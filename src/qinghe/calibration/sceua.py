"""SCE-UA（Shuffled Complex Evolution）全局优化算法。

Duan et al. (1992) 的经典水文模型率定算法，用于最大化目标函数
（这里以纳什效率系数 NSE 为目标，最小化 -NSE）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np


@dataclass
class CalibrationResult:
    x: np.ndarray                 # 最优参数
    f: float                      # 目标函数值（已转回最大化 NSE）
    history: list[float] = None   # 每轮最优目标记录


def sceua(
    objective: Callable[[np.ndarray], float],
    bounds: Sequence[tuple[float, float]],
    n_complexes: int = 5,
    max_evals: int = 2000,
    tol: float = 1e-5,
    seed: int = 0,
) -> CalibrationResult:
    """SCE-UA 最小化 objective。

    Parameters
    ----------
    objective : 待最小化函数（如 -NSE）。
    bounds : 各参数 (lo, hi)。
    n_complexes : 复合形数量。
    max_evals : 目标函数最大调用次数。
    tol : 收敛阈值（几何形状标准差下限）。
    """
    rng = np.random.default_rng(seed)
    lo = np.array([b[0] for b in bounds], dtype=float)
    hi = np.array([b[1] for b in bounds], dtype=float)
    n = lo.size
    m = 2 * n + 1                 # 每个复合形的点数
    p = n_complexes * m           # 种群规模

    # 初始种群（拉丁超立方采样以更好覆盖）
    x = _lhs_sample(lo, hi, p, rng)
    f = np.array([objective(xi) for xi in x])
    evals = p
    history: list[float] = []

    best_idx = int(np.argmin(f))
    best_x = x[best_idx].copy()
    best_f = float(f[best_idx])
    history.append(best_f)

    while evals < max_evals:
        # 排序
        order = np.argsort(f)
        x = x[order]
        f = f[order]

        # 划分复合形（蛇形分区保证每个复合形多样性）
        complexes_x: list[np.ndarray] = []
        complexes_f: list[np.ndarray] = []
        for k in range(n_complexes):
            idx = np.arange(k, p, n_complexes)
            complexes_x.append(x[idx].copy())
            complexes_f.append(f[idx].copy())

        # 进化每个复合形
        for k in range(n_complexes):
            cx, cf = complexes_x[k], complexes_f[k]
            q = n + 1
            alpha = m
            for _ in range(alpha):
                # 三角概率选择 q 个点
                sel = _triangular_select(cx.shape[0], q, rng)
                sub_x = cx[sel]
                sub_f = cf[sel]
                s_order = np.argsort(sub_f)
                sub_x = sub_x[s_order]
                sub_f = sub_f[s_order]

                worst = sub_x[-1]
                # 质心（排除最差点）
                centroid = sub_x[:-1].mean(axis=0)
                r = 2.0 * centroid - worst
                r = np.clip(r, lo, hi)
                fr = objective(r)
                evals += 1

                if fr < sub_f[-1]:
                    new_x, new_f = r, fr
                else:
                    # 收缩
                    c = (centroid + worst) / 2.0
                    c = np.clip(c, lo, hi)
                    fc = objective(c)
                    evals += 1
                    if fc < sub_f[-1]:
                        new_x, new_f = c, fc
                    else:
                        # 随机生成
                        new_x = lo + rng.random(n) * (hi - lo)
                        new_f = objective(new_x)
                        evals += 1

                cx[-1] = new_x
                cf[-1] = new_f

                # 更新全局最优
                if new_f < best_f:
                    best_f = float(new_f)
                    best_x = new_x.copy()

                if evals >= max_evals:
                    break
            if evals >= max_evals:
                break

        history.append(best_f)

        # 收敛判定
        if n_complexes > 0 and x.shape[0] > 1:
            spread = float(np.std(f))
            if spread < tol and evals > p * 2:
                break
        if len(history) > 5 and abs(history[-1] - history[-5]) < tol:
            break

    return CalibrationResult(x=best_x, f=float(best_f), history=history)


def _lhs_sample(lo: np.ndarray, hi: np.ndarray, n: int, rng) -> np.ndarray:
    """拉丁超立方采样。"""
    d = lo.size
    result = np.zeros((n, d))
    for j in range(d):
        perm = rng.permutation(n)
        for i in range(n):
            u = (perm[i] + rng.random()) / n
            result[i, j] = lo[j] + u * (hi[j] - lo[j])
    return result


def _triangular_select(n: int, q: int, rng) -> np.ndarray:
    """按三角概率选择 q 个不重复下标（偏向前段好点）。"""
    probs = np.arange(n, 0, -1, dtype=float)
    probs = probs / probs.sum()
    return rng.choice(n, size=q, replace=False, p=probs)
