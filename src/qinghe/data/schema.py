"""数据包格式定义（Pydantic 模型）。

数据包约定（随课发放的数据应组织成如下结构）：

    data/raw/
    ├── basin.json            # 流域元信息与参数初值
    └── events/
        ├── 20160601.json     # 每场洪水一个文件（或 .csv）
        └── ...

basin.json 示例：
    {
      "name": "青河流域",
      "area_km2": 1240.0,
      "dt_hours": 1.0,
      "warning_level": 1500.0,
      "params": { "K": 1.0, "WUM": 20.0, ... }   // 参数初值（可选）
    }

events/*.json 示例（P/E0/Q 等长，单位 mm/时段、mm/时段、m3/s）：
    {
      "event_id": "20160601",
      "start_time": "2016-06-01T00:00:00",
      "P":  [0.0, 2.3, 5.1, ...],
      "E0": [0.1, 0.1, 0.2, ...],
      "Q":  [12.0, 12.1, 13.0, ...]
    }

也支持 CSV（表头 P,E0,Q 或 P,EM,Q）。
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class BasinInfo(BaseModel):
    name: str = "青河流域"
    area_km2: float = Field(gt=0, description="流域面积 km2")
    dt_hours: float = Field(default=1.0, gt=0, description="时间步长（小时）")
    warning_level: Optional[float] = Field(default=None, description="预警流量阈值 m3/s")
    params: dict[str, float] = Field(default_factory=dict, description="参数初值")


class FloodEvent(BaseModel):
    event_id: str
    start_time: Optional[str] = None
    P: list[float | None] = Field(description="降水 mm/时段（缺测可为 null）")
    E0: list[float | None] = Field(description="蒸散发能力 mm/时段（缺测可为 null）")
    Q: list[float | None] = Field(description="实测流量 m3/s（缺测可为 null）")

    def check_lengths(self) -> None:
        n = len(self.P)
        if len(self.E0) != n or len(self.Q) != n:
            raise ValueError(
                f"场次 {self.event_id} 序列长度不一致: P={len(self.P)}, "
                f"E0={len(self.E0)}, Q={len(self.Q)}"
            )

    @property
    def length(self) -> int:
        return len(self.P)
