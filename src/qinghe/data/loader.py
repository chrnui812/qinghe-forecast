"""数据包读取：加载官方「青河流域数据包-学生版」目录。

目录结构（官方）：
    basin_info.csv / params_initial.csv / events_index.csv / 防汛特征值.csv / 集合预报情景.csv
    events/event1.csv ~ event4.csv
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .schema import BasinInfo, FloodEvent, Scenario

# 6 个雨量站
STATIONS = ["青岭", "石林", "溪口", "龙潭", "白沙", "梅溪"]


class DataPackage:
    """一次加载的数据包：流域信息 + 多场洪水 + 集合预报情景。"""

    def __init__(self, basin: BasinInfo, events: list[FloodEvent], scenarios: list[Scenario]):
        self.basin = basin
        self.events = events
        self.scenarios = scenarios

    def get_event(self, event_id: str) -> FloodEvent:
        for e in self.events:
            if e.event_id == event_id:
                return e
        raise KeyError(f"未找到场次 {event_id}")


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig")


def _load_basin(raw: Path) -> BasinInfo:
    info = _read_csv(raw / "basin_info.csv")
    area = float(info.loc[info["项目"] == "流域面积 F", "取值"].iloc[0])
    dt = float(info.loc[info["项目"] == "数据时段长 Δt", "取值"].iloc[0])
    name = str(info.loc[info["项目"] == "流域名称", "取值"].iloc[0])

    params: dict[str, float] = {}
    params_csv = raw / "params_initial.csv"
    if params_csv.exists():
        prm = _read_csv(params_csv)
        for _, r in prm.iterrows():
            params[str(r["参数"]).strip()] = float(r["参数值"])

    # 防汛特征值：警戒/保证流量
    warning = guarantee = None
    flood_csv = raw / "防汛特征值.csv"
    if flood_csv.exists():
        fv = _read_csv(flood_csv)
        for _, r in fv.iterrows():
            if "警戒" in str(r["项目"]):
                warning = float(r["相应流量(m³/s)"])
            elif "保证" in str(r["项目"]):
                guarantee = float(r["相应流量(m³/s)"])

    return BasinInfo(
        name=name, area_km2=area, dt_hours=dt,
        warning_level=warning, guarantee_level=guarantee, params=params,
    )


def _load_events(raw: Path) -> list[FloodEvent]:
    idx = _read_csv(raw / "events_index.csv")
    events: list[FloodEvent] = []
    for _, row in idx.iterrows():
        eid = str(row["场次编号"])
        df = _read_csv(raw / "events" / f"{eid}.csv")

        stations = {s: df[f"P_{s}(mm)"].tolist() for s in STATIONS}
        ev = FloodEvent(
            event_id=eid,
            purpose=str(row["用途"]),
            start_time=str(row["起始时间"]),
            end_time=str(row["结束时间"]),
            P=df["面雨量P(mm)"].tolist(),
            EM=df["蒸发皿EM(mm)"].tolist(),
            Q=df["实测流量Q(m3/s)"].tolist(),
            stations=stations,
            state0={
                "WU": float(row["初始WU(mm)"]), "WL": float(row["初始WL(mm)"]),
                "WD": float(row["初始WD(mm)"]), "S": float(row["初始S(mm)"]),
                "QS": float(row["初始QS(m³/s)"]), "QI": float(row["初始QI(m³/s)"]),
                "QG": float(row["初始QG(m³/s)"]),
            },
        )
        ev.check_lengths()
        events.append(ev)
    return events


def _load_scenarios(raw: Path) -> list[Scenario]:
    scenarios: list[Scenario] = []
    csv = raw / "集合预报情景.csv"
    if not csv.exists():
        return scenarios
    sc = _read_csv(csv)
    for _, r in sc.iterrows():
        scenarios.append(Scenario(
            scenario_id=str(r["情景编号"]),
            base_event=str(r["基准场次"]),
            scale=float(r["降雨缩放系数"]),
            shift=int(r["雨型时移(时段)"]),
        ))
    return scenarios


def load_data_package(raw_dir: str | Path) -> DataPackage:
    """加载官方数据包目录。"""
    raw = Path(raw_dir)
    if not raw.exists():
        raise FileNotFoundError(f"数据包目录不存在: {raw}")
    if not (raw / "events_index.csv").exists():
        raise FileNotFoundError(f"缺少 events_index.csv，目录不是官方数据包格式: {raw}")

    basin = _load_basin(raw)
    events = _load_events(raw)
    scenarios = _load_scenarios(raw)
    if not events:
        raise ValueError(f"数据包中未找到洪水场次: {raw}")
    return DataPackage(basin=basin, events=events, scenarios=scenarios)
