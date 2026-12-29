"""数据质控（M1）单元测试。"""

from __future__ import annotations

import numpy as np

from qinghe.data.quality import fill_missing, quality_control
from qinghe.data.schema import FloodEvent


def _event(P, E0=None, Q=None):
    n = len(P)
    E0 = E0 if E0 is not None else [0.1] * n
    Q = Q if Q is not None else [1.0] * n
    return FloodEvent(event_id="t", P=P, E0=E0, Q=Q)


def test_detect_missing():
    ev = _event([1.0, None, 3.0])
    cleaned, report = quality_control(ev)
    assert report.n_missing == 1
    assert report.missing_indices == [1]


def test_detect_negative():
    ev = _event([1.0, -5.0, 3.0])
    _, report = quality_control(ev)
    assert report.n_anomaly >= 1


def test_detect_precip_spike():
    ev = _event([1.0, 500.0, 3.0])  # 降水超阈值 200
    _, report = quality_control(ev)
    assert report.n_anomaly >= 1


def test_fill_missing_interpolation():
    ev = _event([1.0, None, 3.0], E0=[0.1, None, 0.3], Q=[5.0, None, 7.0])
    filled = fill_missing(ev)
    assert filled.P[1] == 2.0
    assert filled.Q[1] == 6.0


def test_pass_when_clean():
    ev = _event([1.0, 2.0, 3.0])
    _, report = quality_control(ev)
    assert report.passed
