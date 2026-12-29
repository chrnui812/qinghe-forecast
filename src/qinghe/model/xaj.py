"""新安江（三水源）洪水预报引擎。

模型结构（逐时段连续模拟）：
  1. 三层蒸散发（上、下、深层）
  2. 蓄满产流（张力水蓄水容量曲线）
  3. 自由水蓄水库水源划分（地表 / 壤中 / 地下）
  4. 汇流：地表径流 -> 纳希单位线；壤中流 / 地下径流 -> 线性水库；
     可选马斯京根河道汇流。

输入：降水 P (mm/时段)、蒸散发能力 E0 (mm/时段)。
输出：流域出口流量过程 Q (m3/s)，以及各水源分量、状态序列。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np

from .parameters import XAJParams


@dataclass
class XAJState:
    """模型内部状态（用于留痕回放与实时校正）。"""

    WU: float = 0.0   # 上层张力水 (mm)
    WL: float = 0.0   # 下层张力水 (mm)
    WD: float = 0.0   # 深层张力水 (mm)
    S: float = 0.0    # 自由水蓄量 (mm)
    QI: float = 0.0   # 壤中流消退蓄量 (mm/时段)
    QG: float = 0.0   # 地下水消退蓄量 (mm/时段)

    def to_list(self) -> list[float]:
        return [float(self.WU), float(self.WL), float(self.WD), float(self.S), float(self.QI), float(self.QG)]

    @classmethod
    def from_list(cls, v: Sequence[float]) -> "XAJState":
        return cls(*[float(x) for x in v])


@dataclass
class ForecastResult:
    """一次预报的运行结果。"""

    Q: np.ndarray          # 总出流 (m3/s)
    QS: np.ndarray         # 地表径流分量
    QI: np.ndarray         # 壤中流分量
    QG: np.ndarray         # 地下径流分量
    R: np.ndarray          # 总产流量 (mm)
    RS: np.ndarray         # 地表产流
    RI: np.ndarray         # 壤中流产流
    RG: np.ndarray         # 地下产流
    PE: np.ndarray         # 净雨
    E: np.ndarray          # 蒸散发
    W: np.ndarray          # 张力水蓄量
    S: np.ndarray          # 自由水蓄量
    state: XAJState        # 末态


# 默认预热时长（小时），用于消除初始状态影响
DEFAULT_WARMUP = 72


def default_initial_state(params: XAJParams) -> XAJState:
    """给出一个半饱和的"暴雨前期"初始状态。

    预报、率定、合成数据生成统一使用该函数，保证初始条件口径一致。
    """
    return XAJState(
        WU=params.WUM * 0.5,
        WL=params.WLM * 0.7,
        WD=params.WDM,
        S=params.SM * 0.5,
        QI=0.0,
        QG=0.0,
    )


def _nash_iuh(n: float, k: float, n_step: int) -> np.ndarray:
    """纳希瞬时单位线（离散坐标）。

    u(t) = (1 / (k * Γ(n))) * (t/k)^(n-1) * exp(-t/k)
    返回长度为 n_step 的数组，并归一化到和为 1。
    """
    if k <= 0:
        k = 1e-6
    t = np.arange(n_step, dtype=float) + 0.5
    iuh = (t / k) ** (n - 1.0) * np.exp(-t / k)
    iuh = iuh / (k * math.gamma(n)) if n > 0 else np.zeros_like(iuh)
    s = iuh.sum()
    if s > 0:
        iuh = iuh / s
    return iuh


class XinAnJiang:
    """新安江（三水源）模型引擎。"""

    def __init__(self, params: XAJParams | None = None, dt_hours: float = 1.0):
        self.params = params or XAJParams()
        self.dt = dt_hours

    # ------------------------------------------------------------------ #
    # 核心逐时段演算
    # ------------------------------------------------------------------ #
    def step(self, P: float, E0: float, st: XAJState) -> tuple[dict, XAJState]:
        """单时段演算，返回本时段各分量（mm）与更新后的状态。"""
        p = self.params
        EP = p.K * E0  # 蒸散发能力

        # 1. 三层蒸散发
        if st.WU + P >= EP:
            EU = EP
            EL = 0.0
        else:
            EU = st.WU + P
            deficit = EP - EU
            if st.WL >= p.C * p.WLM:
                EL = deficit * (st.WL / p.WLM)
            else:
                EL = p.C * deficit
            EL = min(EL, st.WL)
        ED = 0.0
        E = EU + EL

        # 2. 净雨
        PE = P - E

        # 3. 张力水蓄量更新（先蒸发消耗、降水补充）
        WU = max(st.WU + P - EU, 0.0)
        WL = max(st.WL - EL, 0.0)
        WD = st.WD
        W0 = st.WU + st.WL + st.WD  # 本时段初始总张力水

        # 4. 蓄满产流
        if PE <= 0:
            R = 0.0
        else:
            WMM = p.WM * (1.0 + p.B) / (1.0 - p.IM)
            A = WMM * (1.0 - (1.0 - min(W0 / p.WM, 1.0)) ** (1.0 / (1.0 + p.B)))
            R_imp = p.IM * PE
            if A + PE >= WMM:
                R_prev = PE - (p.WM - W0)
            else:
                R_prev = PE - p.WM + p.WM * (1.0 - (A + PE) / WMM) ** (1.0 + p.B) + W0
            R = R_imp + max(R_prev, 0.0)

        # 更新总张力水（扣除产流后），并自上而下重分配
        W_new = max(W0 + PE - R, 0.0)
        WU = min(W_new, p.WUM)
        WL = min(max(W_new - p.WUM, 0.0), p.WLM)
        WD = max(W_new - p.WUM - p.WLM, 0.0)

        # 5. 自由水蓄水库水源划分
        if R <= 0:
            RS = RI = RG = 0.0
            S_new = st.S
        else:
            SMM = p.SM * (1.0 + p.EX)
            AU = SMM * (1.0 - (1.0 - min(st.S / p.SM, 1.0)) ** (1.0 / (1.0 + p.EX)))
            if AU + R < SMM:
                S_pre = p.SM * (1.0 - (1.0 - (AU + R) / SMM) ** (1.0 + p.EX))
                RS = max(R - (S_pre - st.S), 0.0)
            else:
                S_pre = p.SM
                RS = max(R - (p.SM - st.S), 0.0)
            RI = p.KI * S_pre
            RG = p.KG * S_pre
            S_new = max(S_pre - RI - RG, 0.0)

        # 6. 线性水库消退（壤中流、地下径流）
        QI_out = p.CI * st.QI + (1.0 - p.CI) * RI
        QG_out = p.CG * st.QG + (1.0 - p.CG) * RG

        nst = XAJState(WU=WU, WL=WL, WD=WD, S=S_new, QI=QI_out, QG=QG_out)
        out = {
            "PE": PE, "E": E, "R": R,
            "RS": RS, "RI": RI, "RG": RG,
            "QI": QI_out, "QG": QG_out, "W": W_new, "S": S_new,
        }
        return out, nst

    # ------------------------------------------------------------------ #
    # 连续模拟
    # ------------------------------------------------------------------ #
    def run(
        self,
        P: Sequence[float],
        E0: Sequence[float],
        state0: XAJState | None = None,
        area_km2: float = 1.0,
        warmup: int = 0,
    ) -> ForecastResult:
        """连续模拟流域出口流量过程。

        Parameters
        ----------
        P, E0 : 逐时段降水与蒸散发能力序列 (mm/时段)，等长。
        state0 : 初始状态，缺省为 0（建议用 warmup 预热）。
        area_km2 : 流域面积 (km2)，用于 mm -> m3/s 换算。
        warmup : 预热时段数，预热期输出置 0（用于消除初始状态影响）。
        """
        P = np.asarray(P, dtype=float)
        E0 = np.asarray(E0, dtype=float)
        assert P.shape == E0.shape, "P 与 E0 长度不一致"
        n = P.size

        st = state0 or XAJState()
        p = self.params

        # 单位线（地表径流卷积）
        k = p.NK / max(p.N, 1e-6)
        iuh = _nash_iuh(p.N, k, min(int(np.ceil(p.NK * 3)) + 1, n + 1))

        Q = np.zeros(n)
        QS = np.zeros(n)
        QI = np.zeros(n)
        QG = np.zeros(n)
        R_arr = np.zeros(n)
        RS_arr = np.zeros(n)
        RI_arr = np.zeros(n)
        RG_arr = np.zeros(n)
        PE_arr = np.zeros(n)
        E_arr = np.zeros(n)
        W_arr = np.zeros(n)
        S_arr = np.zeros(n)

        # 地表径流历史（用于卷积）
        rs_hist = np.zeros(iuh.size)

        # 河道马斯京根（可选）
        muskingum = p.KE > 1e-6
        Qroute = None

        factor = area_km2 / (3.6 * self.dt)  # mm/时段 -> m3/s

        for t in range(n):
            out, st = self.step(float(P[t]), float(E0[t]), st)

            # 地表径流经单位线卷积
            rs_hist = np.roll(rs_hist, 1)
            rs_hist[0] = out["RS"]
            QS[t] = float(np.dot(rs_hist, iuh))

            QI[t] = out["QI"]
            QG[t] = out["QG"]
            Q[t] = (QS[t] + QI[t] + QG[t]) * factor

            R_arr[t] = out["R"]
            RS_arr[t] = out["RS"]
            RI_arr[t] = out["RI"]
            RG_arr[t] = out["RG"]
            PE_arr[t] = out["PE"]
            E_arr[t] = out["E"]
            W_arr[t] = out["W"]
            S_arr[t] = out["S"]

        # 马斯京根河道汇流（对总流量）
        if muskingum:
            Qroute = self._muskingum(Q, p.KE, p.XE)

        if warmup > 0:
            w = min(warmup, n)
            Q[:w] = 0.0
            QS[:w] = 0.0
            QI[:w] = 0.0
            QG[:w] = 0.0
            if Qroute is not None:
                Qroute[:w] = 0.0

        return ForecastResult(
            Q=Q if Qroute is None else Qroute,
            QS=QS, QI=QI, QG=QG,
            R=R_arr, RS=RS_arr, RI=RI_arr, RG=RG_arr,
            PE=PE_arr, E=E_arr, W=W_arr, S=S_arr, state=st,
        )

    def simulate_event(
        self,
        P: Sequence[float],
        E0: Sequence[float],
        area_km2: float,
        warmup: int = DEFAULT_WARMUP,
        state0: XAJState | None = None,
    ) -> ForecastResult:
        """预热 + 事件连续模拟（统一口径）。

        在事件前追加 warmup 时段的零降水预热（蒸散发取事件首值），
        从默认半饱和状态起算，返回与事件等长的 ForecastResult。
        率定、预报、合成数据生成均走此入口，保证初始条件一致。
        """
        P = np.asarray(P, dtype=float)
        E0 = np.asarray(E0, dtype=float)
        e0_warm = float(E0[0]) if E0.size else 0.1
        P_full = np.concatenate([np.zeros(warmup), P])
        E0_full = np.concatenate([np.full(warmup, e0_warm), E0])
        st0 = state0 if state0 is not None else default_initial_state(self.params)
        r = self.run(P_full, E0_full, state0=st0, area_km2=area_km2)
        return ForecastResult(
            Q=r.Q[warmup:], QS=r.QS[warmup:], QI=r.QI[warmup:], QG=r.QG[warmup:],
            R=r.R[warmup:], RS=r.RS[warmup:], RI=r.RI[warmup:], RG=r.RG[warmup:],
            PE=r.PE[warmup:], E=r.E[warmup:], W=r.W[warmup:], S=r.S[warmup:],
            state=r.state,
        )

    @staticmethod
    def _muskingum(Q: np.ndarray, KE: float, XE: float) -> np.ndarray:
        """马斯京根河道汇流（KE 为时段数，XE 为权重）。"""
        n = Q.size
        out = np.zeros_like(Q)
        if n == 0:
            return out
        dt = 1.0
        denom = 2.0 * KE * (1.0 - XE) + dt
        C0 = (dt - 2.0 * KE * XE) / denom
        C1 = (dt + 2.0 * KE * XE) / denom
        C2 = (2.0 * KE * (1.0 - XE) - dt) / denom
        prev_in = 0.0
        prev_out = 0.0
        for t in range(n):
            out[t] = C0 * Q[t] + C1 * prev_in + C2 * prev_out
            prev_in = Q[t]
            prev_out = out[t]
        return out
