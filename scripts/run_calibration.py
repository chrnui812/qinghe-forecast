#!/usr/bin/env python
"""一期流程：率定 → 检验 → 水量平衡 → 敏感性分析 → 过程线图 → 报告数据。

用法：
    python scripts/run_calibration.py [数据包目录] [输出目录]
默认用 data/sample 合成数据，输出到 outputs/。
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
    src_dir = sys.argv[1] if len(sys.argv) > 1 else str(root / "data" / "sample")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    pkg = load_data_package(src_dir)
    area = pkg.basin.area_km2
    dt = pkg.basin.dt_hours
    events = pkg.events

    # 划分：最后一场做检验
    calib_events = events[:-1]
    valid_event = events[-1]

    print(f"数据包: {pkg.basin.name} 面积={area} km2 dt={dt}h")
    print(f"率定场次: {len(calib_events)}, 检验场次: {valid_event.event_id}")

    # 率定（用参数初值作为优化起点，若无则默认）
    init = XAJParams()
    for k, v in pkg.basin.params.items():
        if hasattr(init, k):
            setattr(init, k, v)

    cal = Calibrator(basin_area_km2=area, dt_hours=dt)
    best, cal_metrics = cal.calibrate(calib_events, init_params=init, max_evals=3000, seed=0)

    # 检验场
    valid_res = cal.run_event(valid_event, best)
    v = valid_res.metrics

    print("\n=== 率定结果（各场 NSE）===")
    for eid, m in cal_metrics.items():
        print(f"  {eid}: NSE={m.nse:.4f} RMSE={m.rmse:.3f} 水量误差={m.volume_error:.2f}%")
    print(f"\n=== 检验场 {valid_event.event_id} ===")
    print(f"  NSE={v.nse:.4f} (要求>0.85)  RMSE={v.rmse:.3f}  峰现误差={v.peak_time_error}时段")
    print(f"  峰现流量误差={v.peak_error:.2f}%  水量平衡误差={v.volume_error:.2f}%")

    # 敏感性分析
    sens = sensitivity_analysis(calib_events, best, area, dt_hours=dt, frac=0.15)
    print("\n=== 敏感性分析（NSE 平均变化降序）===")
    for name, val in sens.items():
        print(f"  {name}: {val:.4f}")

    # 绘制过程线
    plot_hydrograph(
        valid_res.sim_Q, obs_Q=valid_res.obs_Q,
        title=f"检验场 {valid_event.event_id} 过程线对比 (NSE={v.nse:.3f})",
        dt_hours=dt, out_path=out_dir / f"{valid_event.event_id}_hydrograph.png",
    )

    # 输出报告数据
    report = {
        "basin": pkg.basin.model_dump(),
        "n_calib": len(calib_events),
        "validation_event": valid_event.event_id,
        "calibrated_params": best.to_dict(),
        "calib_metrics": {eid: m.summary() for eid, m in cal_metrics.items()},
        "validation_metrics": v.summary(),
        "sensitivity": sens,
        "check": {
            "validation_nse_gt_085": bool(v.nse > 0.85),
            "water_balance_ok": bool(abs(v.volume_error) < 15.0),
        },
    }
    (out_dir / "calibration_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n报告已写入 {out_dir / 'calibration_report.json'}")
    print(f"过程线图已写入 {out_dir / (valid_event.event_id + '_hydrograph.png')}")


if __name__ == "__main__":
    main()
