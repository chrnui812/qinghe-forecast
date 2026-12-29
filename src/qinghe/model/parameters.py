"""新安江（三水源）模型参数定义与率定边界。

参数采用"蓄满产流 + 三层蒸散发 + 自由水蓄水库水源划分 +
纳希单位线/线性水库汇流"的标准结构。除注明外，单位均为 mm 或无量纲，
时间步长为 1 小时（可配置）。
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict, replace


@dataclass
class XAJParams:
    """新安江模型参数集。

    字段含义：
    - K   : 蒸散发折算系数（EP = K * E0）
    - WUM : 上层张力水容量 (mm)
    - WLM : 下层张力水容量 (mm)
    - WDM : 深层张力水容量 (mm)
    - C   : 深层蒸散发折算系数
    - B   : 张力水蓄水容量曲线指数
    - IM  : 不透水面积比例
    - SM  : 自由水蓄水容量 (mm)
    - EX  : 自由水蓄水容量曲线指数
    - KI  : 壤中流出流系数（对自由水蓄量的比例/时段）
    - KG  : 地下水出流系数（对自由水蓄量的比例/时段）
    - CI  : 壤中流消退系数（线性水库）
    - CG  : 地下水消退系数（线性水库）
    - N   : 纳希单位线水库数
    - NK  : 纳希单位线滞时（时段数，K = NK / N）
    - KE  : 马斯京根河道汇流滞时（时段，0 表示不做河道汇流）
    - XE  : 马斯京根权重系数
    """

    K: float = 1.0
    WUM: float = 20.0
    WLM: float = 80.0
    WDM: float = 40.0
    C: float = 0.16
    B: float = 0.3
    IM: float = 0.01
    SM: float = 30.0
    EX: float = 1.5
    KI: float = 0.30
    KG: float = 0.35
    CI: float = 0.85
    CG: float = 0.99
    N: float = 2.0
    NK: float = 3.0
    KE: float = 0.0
    XE: float = 0.3

    @property
    def WM(self) -> float:
        """流域平均张力水容量 = 上 + 下 + 深三层。"""
        return self.WUM + self.WLM + self.WDM

    def as_array(self, names: list[str]) -> list[float]:
        return [getattr(self, n) for n in names]

    def to_dict(self) -> dict[str, float]:
        return asdict(self)

    def copy(self) -> "XAJParams":
        return replace(self)

    def clip(self) -> "XAJParams":
        """将参数裁剪到物理合法区间。"""
        b = CALIBRATION_BOUNDS
        for name, (lo, hi) in b.items():
            setattr(self, name, float(min(max(getattr(self, name), lo), hi)))
        self.WUM = max(self.WUM, 1.0)
        self.WLM = max(self.WLM, 1.0)
        self.WDM = max(self.WDM, 0.0)
        self.SM = max(self.SM, 0.1)
        # 自由水出流系数之和不能超过 1（避免负蓄量）
        if self.KI + self.KG > 0.95:
            s = self.KI + self.KG
            self.KI *= 0.95 / s
            self.KG *= 0.95 / s
        self.N = max(self.N, 0.5)
        self.NK = max(self.NK, 0.5)
        return self


# 率定参数及搜索边界（用于 SCE-UA / DE 优化）
CALIBRATION_BOUNDS: dict[str, tuple[float, float]] = {
    "K": (0.5, 1.5),
    "WUM": (5.0, 30.0),
    "WLM": (60.0, 120.0),
    "C": (0.05, 0.25),
    "B": (0.1, 0.5),
    "SM": (10.0, 60.0),
    "EX": (0.5, 2.0),
    "KI": (0.0, 0.6),
    "KG": (0.0, 0.6),
    "CI": (0.5, 0.95),
    "CG": (0.95, 0.999),
    "N": (1.0, 5.0),
    "NK": (1.0, 15.0),
}

# 率定参数的默认取值（作为优化初始点）
CALIBRATION_DEFAULTS: dict[str, float] = {
    "K": 1.0,
    "WUM": 20.0,
    "WLM": 80.0,
    "C": 0.16,
    "B": 0.3,
    "SM": 30.0,
    "EX": 1.5,
    "KI": 0.30,
    "KG": 0.35,
    "CI": 0.85,
    "CG": 0.99,
    "N": 2.0,
    "NK": 3.0,
}
