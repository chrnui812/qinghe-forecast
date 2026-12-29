"""新安江（三水源，v2）洪水预报引擎。

精确对齐官方教学数据包口径（xaj_model.py）：

  1. 三层蒸散发（含深层 ED）
  2. 蓄满产流（含串层溢出 W_over、产流面积比 FR、不透水产流 RIM）
  3. 自由水蓄水库三水源划分（地表/壤中/地下）
  4. 汇流：三水源均为线性水库（CS/CI/CG）
  5. 总出流经马斯京根河道演算至出口断面（KE/X）

时段长 Δt=6h，流域面积 F=2000 km²，换算系数 U=F/(3.6Δt)=92.6。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .parameters import XAJParams


@dataclass
class XAJState:
    """模型内部状态（与官方 state0 口径一致）。

    WU/WL/WD/S 单位 mm；QS/QI/QG 为三水源初始出流，单位 m³/s。
    """

    WU: float = 0.0
    WL: float = 0.0
    WD: float = 0.0
    S: float = 0.0
    QS: float = 0.0
    QI: float = 0.0
    QG: float = 0.0

    def to_list(self) -> list[float]:
        return [float(self.WU), float(self.WL), float(self.WD), float(self.S),
                float(self.QS), float(self.QI), float(self.QG)]

    @classmethod
    def from_list(cls, v: Sequence[float]) -> "XAJState":
        return cls(*[float(x) for x in v])

    @classmethod
    def from_dict(cls, d: dict) -> "XAJState":
        return cls(
            WU=float(d.get("WU", 0.0)), WL=float(d.get("WL", 0.0)), WD=float(d.get("WD", 0.0)),
            S=float(d.get("S", 0.0)), QS=float(d.get("QS", 0.0)),
            QI=float(d.get("QI", 0.0)), QG=float(d.get("QG", 0.0)),
        )


@dataclass
class ForecastResult:
    """一次预报的运行结果（对齐官方返回字段）。"""

    Q: np.ndarray      # 出口断面流量（经河道演算，m³/s）
    Q_in: np.ndarray   # 流域入库断面流量（河道演算前）
    QS: np.ndarray     # 地表径流分量 (m³/s)
    QI: np.ndarray     # 壤中流分量 (m³/s)
    QG: np.ndarray     # 地下径流分量 (m³/s)
    R: np.ndarray      # 总产流量 (mm，含不透水 RIM 与串层溢出 W_over)
    RIM: np.ndarray    # 不透水面积产流 (mm)
    W_over: np.ndarray # 串层溢出产流 (mm)
    E: np.ndarray      # 蒸散发 (mm)
    W: np.ndarray      # 张力水蓄量 (mm)
    S: np.ndarray      # 自由水蓄量 (mm)
    state: XAJState    # 末态


class XinAnJiang:
    """新安江（三水源，v2）模型引擎。"""

    def __init__(self, params: XAJParams | None = None,
                 area_km2: float = 2000.0, dt_hours: float = 6.0):
        self.params = params or XAJParams()
        self.area_km2 = area_km2
        self.dt = dt_hours
        self.u = area_km2 / (3.6 * dt_hours)  # mm/时段 -> m³/s

    # ------------------------------------------------------------------ #
    # 各环节（对齐官方）
    # ------------------------------------------------------------------ #
    def _evapotranspire(self, P, EP, WU, WL, WD):
        p = self.params
        if WU + P >= EP:
            EU, EL, ED = EP, 0.0, 0.0
        else:
            EU = WU + P
            if WL >= p.C * p.WLM:
                EL = min((EP - EU) * WL / p.WLM, WL)
                ED = 0.0
            elif WL >= p.C * (EP - EU):
                EL = p.C * (EP - EU)
                ED = 0.0
            else:
                EL = WL
                ED = min(p.C * (EP - EU) - EL, WD)
        return EU + EL + ED, WU + P - EU, WL - EL, WD - ED

    def _runoff(self, PE, W):
        p = self.params
        WM = p.WM
        W_over = max(W - WM, 0.0)
        W = min(W, WM)
        if PE <= 0.0:
            return W_over, 0.0, 0.0, W_over
        WMM = WM * (1.0 + p.B)
        A0 = WMM * (1.0 - (1.0 - W / WM) ** (1.0 / (1.0 + p.B)))
        if PE + A0 < WMM:
            R = PE - WM + W + WM * (1.0 - (PE + A0) / WMM) ** (1.0 + p.B)
        else:
            R = PE - (WM - W)
        R = max(R, 0.0) + W_over
        RIM = PE * p.IM
        FR = max(R - W_over, 0.0) / PE
        return R, RIM, FR, W_over

    def _split_sources(self, R_perm, FR, S):
        p = self.params
        S = min(max(S, 0.0), p.SM)
        if R_perm <= 0.0 or FR <= 0.0:
            return 0.0, 0.0, 0.0, S
        SMM = p.SM * (1.0 + p.EX)
        AU = SMM * (1.0 - (1.0 - S / p.SM) ** (1.0 / (1.0 + p.EX)))
        if R_perm + AU < SMM:
            RB = FR * (R_perm - (p.SM - S) + p.SM * (1.0 - (R_perm + AU) / SMM) ** (1.0 + p.EX))
        else:
            RB = FR * (R_perm - p.SM + S)
        RI = p.KI * S * FR
        RG = p.KG * S * FR
        if RI + RG > RB:
            f = RB / (RI + RG)
            RI *= f
            RG *= f
        RS = max(RB - RI - RG, 0.0)
        S_raw = S + R_perm - RB
        S_new = min(max(S_raw, 0.0), p.SM)
        RS = RS + max(S_raw - p.SM, 0.0)
        return RS, RI, RG, S_new

    def _route(self, RS_s, RI, RG, QS0, QI0, QG0):
        p = self.params
        n = len(RS_s)
        QS = np.zeros(n); QI = np.zeros(n); QG = np.zeros(n)
        qs, qi, qg = QS0, QI0, QG0
        for t in range(n):
            qs = p.CS * qs + (1.0 - p.CS) * self.u * RS_s[t]
            qi = p.CI * qi + (1.0 - p.CI) * self.u * RI[t]
            qg = p.CG * qg + (1.0 - p.CG) * self.u * RG[t]
            QS[t], QI[t], QG[t] = qs, qi, qg
        return QS, QI, QG

    def _muskingum(self, I, KE, x):
        dt = self.dt
        den = KE - KE * x + 0.5 * dt
        C0 = (0.5 * dt - KE * x) / den
        C1 = (0.5 * dt + KE * x) / den
        C2 = (KE - KE * x - 0.5 * dt) / den
        O = np.zeros(len(I))
        O[0] = I[0]
        for t in range(1, len(I)):
            O[t] = C0 * I[t] + C1 * I[t - 1] + C2 * O[t - 1]
        return O

    # ------------------------------------------------------------------ #
    # 连续模拟
    # ------------------------------------------------------------------ #
    def run(self, P: Sequence[float], EM: Sequence[float],
            state0: XAJState | None = None) -> ForecastResult:
        """正向模拟出口断面流量过程。

        Parameters
        ----------
        P, EM : 逐时段面雨量(mm)、蒸发皿蒸发(mm)，等长。
        state0 : 初始状态（含三水源初始出流 QS/QI/QG，m³/s）。
        """
        P = np.asarray(P, dtype=float)
        EM = np.asarray(EM, dtype=float)
        assert P.shape == EM.shape, "P 与 EM 长度不一致"
        n = P.size
        p = self.params

        st = state0 or XAJState()
        WU = min(st.WU, p.WUM); WL = min(st.WL, p.WLM); WD = min(st.WD, p.WDM)
        S = min(st.S, p.SM)
        QS0 = st.QS; QI0 = st.QI; QG0 = st.QG

        E_a = np.zeros(n); R_a = np.zeros(n); W_a = np.zeros(n); S_a = np.zeros(n)
        RIM_a = np.zeros(n); Wover_a = np.zeros(n)
        RSs = np.zeros(n); RIa = np.zeros(n); RGa = np.zeros(n)

        for t in range(n):
            W0 = WU + WL + WD
            EP = p.K * EM[t]
            E, WU, WL, WD = self._evapotranspire(P[t], EP, WU, WL, WD)
            PE = P[t] - E
            R, RIM, FR, W_over = self._runoff(max(PE, 0.0), W0)
            W_new = min(W0, p.WM) + PE - (R - W_over)
            W_new = min(max(W_new, 0.0), p.WM)
            WU = min(W_new, p.WUM)
            WL = min(max(W_new - WU, 0.0), p.WLM)
            WD = max(W_new - WU - WL, 0.0)
            RS, RI, RG, S = self._split_sources(R - W_over, FR, S)
            RSs[t] = RS + RIM + W_over
            RIa[t] = RI
            RGa[t] = RG
            E_a[t] = E
            R_a[t] = R + RIM
            RIM_a[t] = RIM
            Wover_a[t] = W_over
            W_a[t] = W_new
            S_a[t] = S

        QS, QI, QG = self._route(RSs, RIa, RGa, QS0, QI0, QG0)
        Q_in = QS + QI + QG
        Q = self._muskingum(Q_in, p.KE, p.X)

        return ForecastResult(
            Q=Q, Q_in=Q_in, QS=QS, QI=QI, QG=QG,
            R=R_a, RIM=RIM_a, W_over=Wover_a, E=E_a, W=W_a, S=S_a,
            state=XAJState(WU=WU, WL=WL, WD=WD, S=S, QS=float(QS[-1]), QI=float(QI[-1]), QG=float(QG[-1])),
        )
