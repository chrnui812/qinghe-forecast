#!/usr/bin/env python
"""生成黄金数据集（golden baseline）。

用官方参数初值 + 官方初始状态正向模拟 4 场洪水，把输入与黄金输出
（与官方 xaj_model.py 逐场一致）存为 data/golden/golden_baseline.json，
供回归测试与演示使用。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qinghe.data.loader import load_data_package  # noqa: E402
from qinghe.model import XinAnJiang, XAJParams, XAJState  # noqa: E402

# 官方初值下的 DC 基准（xaj_model.py + params_initial.csv + events_index.csv）
DC_BASELINE = {"event1": 0.8187, "event2": 0.7495, "event3": 0.7363, "event4": 0.8098}


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    src_dir = sys.argv[1] if len(sys.argv) > 1 else str(root / "data" / "raw")
    pkg = load_data_package(src_dir)
    area, dt = pkg.basin.area_km2, pkg.basin.dt_hours
    params = XAJParams()  # 默认即官方参数初值

    golden = {
        "name": "青河流域洪水预报黄金数据集",
        "area_km2": area,
        "dt_hours": dt,
        "params_initial": params.to_dict(),
        "dc_baseline": DC_BASELINE,
        "events": {},
    }
    for ev in pkg.events:
        st = XAJState.from_dict(ev.state0)
        r = XinAnJiang(params, area_km2=area, dt_hours=dt).run(ev.P, ev.EM, state0=st)
        golden["events"][ev.event_id] = {
            "purpose": ev.purpose,
            "state0": ev.state0,
            "P": [round(x, 3) for x in ev.P],
            "EM": [round(x, 4) for x in ev.EM],
            "Q_obs": [round(x, 3) for x in ev.Q],
            "Q_golden": [round(float(x), 4) for x in r.Q],
        }

    out = root / "data" / "golden" / "golden_baseline.json"
    out.write_text(json.dumps(golden, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"黄金数据集已生成: {out}")


if __name__ == "__main__":
    main()
