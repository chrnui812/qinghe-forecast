"""率定与评价单元测试。"""

from __future__ import annotations

import numpy as np

from qinghe.calibration.calibrator import Calibrator, sensitivity_analysis
from qinghe.data.synthetic import TRUE_PARAMS


def test_calibration_recovers_high_nse(synthetic_events):
    events, basin = synthetic_events
    cal = Calibrator(basin_area_km2=basin["area_km2"])
    best, metrics = cal.calibrate(events[:3], max_evals=400, seed=0)
    mean_nse = float(np.mean([m.nse for m in metrics.values()]))
    assert mean_nse > 0.8, f"率定 NSE 过低: {mean_nse}"


def test_sensitivity_analysis_runs(synthetic_events):
    events, basin = synthetic_events
    sens = sensitivity_analysis(events[:2], TRUE_PARAMS, basin["area_km2"], frac=0.1)
    assert len(sens) > 0
    # 所有敏感性应为非负
    assert all(v >= 0 for v in sens.values())


def test_metrics_vs_true_params(synthetic_events):
    events, basin = synthetic_events
    cal = Calibrator(basin_area_km2=basin["area_km2"])
    res = cal.run_event(events[0], TRUE_PARAMS)
    assert res.metrics.nse > 0.9
