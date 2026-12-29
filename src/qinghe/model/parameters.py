"""新安江（三水源，v2）模型参数定义与率定边界。

对齐官方教学数据包口径：16 个参数，地表/壤中/地下三水源均为线性水库，
出口流量经马斯京根河道演算。时段长 Δt=6h，流域面积 F=2000 km²。
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, replace


@dataclass
class XAJParams:
    """新安江模型参数集（16 个）。

    - K   : 蒸发皿折算系数（EP = K * EM）
    - WUM : 上层张力水容量 (mm)
    - WLM : 下层张力水容量 (mm)
    - WDM : 深层张力水容量 (mm)
    - C   : 深层蒸散发系数
    - B   : 蓄水容量曲线指数
    - IM  : 不透水面积比
    - SM  : 自由水蓄水容量 (mm)
    - EX  : 自由水蓄水容量曲线指数
    - KI  : 壤中流出流系数
    - KG  : 地下径流出流系数
    - CS  : 地表径流消退系数（线性水库）
    - CI  : 壤中流消退系数（线性水库）
    - CG  : 地下径流消退系数（线性水库）
    - KE  : 马斯京根河段传播时间 (h)
    - X   : 马斯京根楔蓄权重 (0~0.5)
    """

    K: float = 0.75
    WUM: float = 15.0
    WLM: float = 70.0
    WDM: float = 25.0
    C: float = 0.2
    B: float = 0.5
    IM: float = 0.02
    SM: float = 35.0
    EX: float = 1.5
    KI: float = 0.35
    KG: float = 0.1
    CS: float = 0.55
    CI: float = 0.5
    CG: float = 0.95
    KE: float = 6.0
    X: float = 0.3

    @property
    def WM(self) -> float:
        """流域平均张力水容量 = 上 + 下 + 深三层。"""
        return self.WUM + self.WLM + self.WDM

    def as_array(self, names: list[str]) -> list[float]:
        return [getattr(self, n) for n in names]

    def to_dict(self) -> dict[str, float]:
        return {k: float(v) for k, v in asdict(self).items()}

    def copy(self) -> "XAJParams":
        return replace(self)

    def clip(self) -> "XAJParams":
        """将参数裁剪到官方参考范围。"""
        for name, (lo, hi) in CALIBRATION_BOUNDS.items():
            setattr(self, name, float(min(max(getattr(self, name), lo), hi)))
        self.WUM = max(self.WUM, 0.1)
        self.WLM = max(self.WLM, 0.1)
        self.WDM = max(self.WDM, 0.0)
        self.SM = max(self.SM, 0.1)
        self.CS = min(max(self.CS, 0.0), 0.999)
        self.CI = min(max(self.CI, 0.0), 0.999)
        self.CG = min(max(self.CG, 0.0), 0.999)
        return self


# 率定参数及搜索边界（官方参考范围，params_initial.csv）
CALIBRATION_BOUNDS: dict[str, tuple[float, float]] = {
    "K": (0.7, 1.1),
    "WUM": (10.0, 25.0),
    "WLM": (50.0, 90.0),
    "WDM": (10.0, 40.0),
    "C": (0.1, 0.2),
    "B": (0.1, 0.5),
    "IM": (0.0, 0.05),
    "SM": (15.0, 40.0),
    "EX": (0.5, 2.0),
    "KI": (0.1, 0.4),
    "KG": (0.05, 0.25),
    "CS": (0.4, 0.8),
    "CI": (0.5, 0.9),
    "CG": (0.9, 0.99),
    "KE": (6.0, 18.0),
    "X": (0.0, 0.4),
}

# 率定参数默认取值（参数初值，作为优化起点）
CALIBRATION_DEFAULTS: dict[str, float] = {
    "K": 0.75, "WUM": 15.0, "WLM": 70.0, "WDM": 25.0,
    "C": 0.2, "B": 0.5, "IM": 0.02, "SM": 35.0, "EX": 1.5,
    "KI": 0.35, "KG": 0.1, "CS": 0.55, "CI": 0.5, "CG": 0.95,
    "KE": 6.0, "X": 0.3,
}
