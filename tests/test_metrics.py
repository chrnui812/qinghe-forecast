"""评价指标单元测试。"""

from __future__ import annotations

import numpy as np

from qinghe.calibration.metrics import evaluate


def test_nse_perfect_is_one():
    o = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    m = evaluate(o, o.copy())
    assert abs(m.nse - 1.0) < 1e-9


def test_nse_zero_for_mean():
    o = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    s = np.full_like(o, o.mean())
    m = evaluate(o, s)
    assert abs(m.nse - 0.0) < 1e-9


def test_rmse_positive():
    o = np.array([1.0, 2.0, 3.0])
    s = np.array([1.0, 3.0, 3.0])
    m = evaluate(o, s)
    assert m.rmse > 0


def test_volume_error():
    o = np.array([10.0, 20.0, 30.0])
    s = np.array([11.0, 22.0, 33.0])  # 高 10%
    m = evaluate(o, s)
    assert abs(m.volume_error - 10.0) < 1e-6


def test_peak_time_error():
    o = np.array([1.0, 5.0, 2.0])
    s = np.array([1.0, 2.0, 5.0])
    m = evaluate(o, s)
    assert m.peak_time_error == 1


def test_nan_handling():
    o = np.array([1.0, np.nan, 3.0])
    s = np.array([1.0, 2.0, 3.0])
    m = evaluate(o, s)
    assert abs(m.nse - 1.0) < 1e-9
