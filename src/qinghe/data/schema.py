"""数据包格式定义（对齐官方教学数据包）。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class BasinInfo(BaseModel):
    name: str = "青河流域（虚拟教学流域）"
    area_km2: float = Field(gt=0, description="流域面积 km2")
    dt_hours: float = Field(default=6.0, gt=0, description="时间步长（小时）")
    warning_level: Optional[float] = Field(default=None, description="警戒流量 m3/s")
    guarantee_level: Optional[float] = Field(default=None, description="保证流量 m3/s")
    params: dict[str, float] = Field(default_factory=dict, description="参数初值")
    station_weights: dict[str, float] = Field(default_factory=dict, description="泰森权重")


class FloodEvent(BaseModel):
    event_id: str
    purpose: str = "率定"                       # 率定 / 检验
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    P: list[float | None] = Field(description="面雨量 mm/时段（缺测可为 null）")
    EM: list[float | None] = Field(description="蒸发皿蒸发 mm/时段（缺测可为 null）")
    Q: list[float | None] = Field(description="实测流量 m3/s（缺测可为 null）")
    stations: dict[str, list[float]] = Field(default_factory=dict, description="6 站雨量")
    state0: dict[str, float] = Field(default_factory=dict, description="初始状态 WU/WL/WD/S/QS/QI/QG")

    def check_lengths(self) -> None:
        n = len(self.P)
        if len(self.EM) != n or len(self.Q) != n:
            raise ValueError(
                f"场次 {self.event_id} 序列长度不一致: P={len(self.P)}, "
                f"EM={len(self.EM)}, Q={len(self.Q)}"
            )

    @property
    def length(self) -> int:
        return len(self.P)


class Scenario(BaseModel):
    """集合预报情景（二期 O3）。"""

    scenario_id: str            # S01..S15
    base_event: str             # 基准场次（event2）
    scale: float                # 降雨缩放系数 0.8~1.2
    shift: int                  # 雨型时移（时段，负值前移）
