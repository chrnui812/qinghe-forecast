#!/usr/bin/env python
"""一期流程：率定 → 检验 → 水量平衡 → 敏感性分析 → 过程线图 → 报告数据。

用法：
    python scripts/run_calibration.py [官方数据包目录] [输出目录]
默认数据包目录为青河流域数据包-学生版，输出到 outputs/。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402

from qinghe.calibration.calibrator import Calibrator, sensitivity_analysis  # noqa: E402
from qinghe.data.loader import load_data_package  # noqa: E402
from qinghe.model import XAJParams  # noqa: E402
from qinghe.services.plotting import plot_hydrograph  # noqa: E402

def main() -> None:
    root = Path(__file__).resolve().parents[1]
    src_dir = sys.argv[1] if len(sys.argv) > 1 else str(root / "data" / "raw")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    pkg = load_data_package(src_dir)
    area = pkg.basin.area_km2
    dt = pkg.basin.dt_hours
    events = pkg.events

    calib_events = [e for e in events if e.purpose != "检验"]
    valid_events = [e for e in events if e.purpose == "检验"]

    print(f"数据包: {pkg.basin.name} 面积={area} km2 dt={dt}h")
    print(f"率定场次: {[e.event_id for e in calib_events]}, 检验场次: {[e.event_id for e in valid_events]}")

    # 参数初值作为优化起点
    init = XAJParams()
    for k, v in pkg.basin.params.items():
        if hasattr(init, k):
            setattr(init, k, v)

    cal = Calibrator(basin_area_km2=area, dt_hours=dt)
    best, cal_metrics = cal.calibrate(calib_events, init_params=init, max_evals=3000, seed=0)

    print("\n=== 率定结果（各场 DC）===")
    for eid, m in cal_metrics.items():
        print(f"  {eid}: DC={m.nse:.4f} RMSE={m.rmse:.3f} 水量误差={m.volume_error:.2f}%")

    # 率定场过程线对比图
    for ev in calib_events:
        r = cal.run_event(ev, best)
        plot_hydrograph(
            r.sim_Q, obs_Q=r.obs_Q,
            title=f"率定场 {ev.event_id} 过程线对比 (DC={r.metrics.nse:.3f})",
            dt_hours=dt, out_path=out_dir / f"{ev.event_id}_hydrograph.png",
        )

    # 检验场
    print("\n=== 检验场 ===")
    valid_report = {}
    for ev in valid_events:
        r = cal.run_event(ev, best)
        m = r.metrics
        valid_report[ev.event_id] = m.summary()
        print(f"  {ev.event_id}: DC={m.nse:.4f} (甲级≥0.90) RMSE={m.rmse:.3f} "
              f"峰现误差={m.peak_time_error}时段 水量平衡={m.volume_error:.2f}%")
        plot_hydrograph(
            r.sim_Q, obs_Q=r.obs_Q,
            title=f"检验场 {ev.event_id} 过程线对比 (DC={m.nse:.3f})",
            dt_hours=dt, out_path=out_dir / f"{ev.event_id}_hydrograph.png",
        )

    # 敏感性分析
    sens = sensitivity_analysis(calib_events, best, area, dt_hours=dt, frac=0.15)
    print("\n=== 敏感性分析（DC 平均变化降序）===")
    for name, val in sens.items():
        print(f"  {name}: {val:.4f}")

    # 输出报告数据
    report = {
        "basin": {"name": pkg.basin.name, "area_km2": area, "dt_hours": dt},
        "n_calib": len(calib_events),
        "validation_events": [e.event_id for e in valid_events],
        "calibrated_params": best.to_dict(),
        "calib_metrics": {eid: m.summary() for eid, m in cal_metrics.items()},
        "validation_metrics": valid_report,
        "sensitivity": sens,
        "check": {
            ev.event_id: bool(r.nse > 0.90)
            for ev in valid_events for r in [cal.run_event(ev, best).metrics]
        },
    }
    (out_dir / "calibration_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n报告已写入 {out_dir / 'calibration_report.json'}")


if __name__ == "__main__":
    main()
