"""数据包读取：从 data/raw 目录加载流域信息与洪水场次。"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .schema import BasinInfo, FloodEvent


class DataPackage:
    """一次加载的数据包：流域信息 + 多场洪水。"""

    def __init__(self, basin: BasinInfo, events: list[FloodEvent]):
        self.basin = basin
        self.events = events

    def get_event(self, event_id: str) -> FloodEvent:
        for e in self.events:
            if e.event_id == event_id:
                return e
        raise KeyError(f"未找到场次 {event_id}")


def _load_basin(path: Path) -> BasinInfo:
    data = json.loads(path.read_text(encoding="utf-8"))
    return BasinInfo(**data)


def _load_event_json(path: Path) -> FloodEvent:
    data = json.loads(path.read_text(encoding="utf-8"))
    ev = FloodEvent(**data)
    ev.check_lengths()
    return ev


def _load_event_csv(path: Path) -> FloodEvent:
    df = pd.read_csv(path)
    # 兼容表头 P,E0,Q 或 P,EM,Q
    cols = {c.strip().lower(): c for c in df.columns}
    def pick(*names):
        for n in names:
            if n in cols:
                return cols[n]
        raise KeyError(f"CSV 缺列，需要 {names} 之一，实际列: {list(df.columns)}")

    p_col = pick("p")
    e_col = pick("e0", "em")
    q_col = pick("q")
    ev = FloodEvent(
        event_id=path.stem,
        P=df[p_col].tolist(),
        E0=df[e_col].tolist(),
        Q=df[q_col].tolist(),
    )
    ev.check_lengths()
    return ev


def load_data_package(raw_dir: str | Path) -> DataPackage:
    """加载数据包目录。

    目录结构：<raw_dir>/basin.json 与 <raw_dir>/events/*.json|csv
    """
    raw = Path(raw_dir)
    if not raw.exists():
        raise FileNotFoundError(f"数据包目录不存在: {raw}")

    basin_path = raw / "basin.json"
    if not basin_path.exists():
        raise FileNotFoundError(f"缺少 basin.json: {basin_path}")

    basin = _load_basin(basin_path)

    events_dir = raw / "events"
    events: list[FloodEvent] = []
    if events_dir.exists():
        for f in sorted(events_dir.iterdir()):
            if f.suffix.lower() == ".json":
                events.append(_load_event_json(f))
            elif f.suffix.lower() == ".csv":
                events.append(_load_event_csv(f))
    else:
        # 兼容：场次文件直接放在 raw 目录下
        for f in sorted(raw.iterdir()):
            if f.name == "basin.json":
                continue
            if f.suffix.lower() in (".json", ".csv"):
                events.append(
                    _load_event_json(f) if f.suffix.lower() == ".json" else _load_event_csv(f)
                )

    if not events:
        raise ValueError(f"数据包中未找到任何洪水场次: {raw}")
    return DataPackage(basin=basin, events=events)
