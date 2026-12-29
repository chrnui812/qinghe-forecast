"""率定与评价单元测试。"""

from __future__ import annotations

import numpy as np

from qinghe.calibration.calibrator import Calibrator, sensitivity_analysis
from qinghe.model import XAJParams


def test_calibration_reaches_first_grade(data_package):
    """率定 event1~3，检验 event4，DC 应达甲级（≥0.90）。"""
    area, dt = data_package.basin.area_km2, data_package.basin.dt_hours
    calib = [e for e in data_package.events if e.purpose != "检验"]
    valid = [e for e in data_package.events if e.purpose == "检验"]

    cal = Calibrator(basin_area_km2=area, dt_hours=dt)
    best, metrics = cal.calibrate(calib, init_params=XAJParams(), max_evals=600, seed=0)

    mean_nse = float(np.mean([m.nse for m in metrics.values()]))
    assert mean_nse > 0.9, f"率定 DC 均值过低: {mean_nse}"

    for ev in valid:
        m = cal.run_event(ev, best).metrics
        assert m.nse > 0.90, f"检验场 {ev.event_id} DC={m.nse:.4f} 未达甲级"


def test_sensitivity_analysis_runs(data_package):
    area, dt = data_package.basin.area_km2, data_package.basin.dt_hours
    calib = [e for e in data_package.events if e.purpose != "检验"]
    sens = sensitivity_analysis(calib, XAJParams(), area, dt_hours=dt, frac=0.1)
    assert len(sens) == 16
    assert all(v >= 0 for v in sens.values())
