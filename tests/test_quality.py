"""数据质控（M1）单元测试。"""

from __future__ import annotations

from qinghe.data.quality import fill_missing, quality_control
from qinghe.data.schema import FloodEvent


def _event(P, EM=None, Q=None):
    n = len(P)
    EM = EM if EM is not None else [0.5] * n
    Q = Q if Q is not None else [10.0] * n
    return FloodEvent(event_id="t", P=P, EM=EM, Q=Q)


def test_detect_missing():
    ev = _event([1.0, None, 3.0])
    _, report = quality_control(ev)
    assert report.n_missing == 1
    assert report.missing_indices == [1]


def test_detect_missing_mark():
    ev = _event([1.0, -999.0, 3.0])
    _, report = quality_control(ev)
    assert report.n_missing == 1


def test_detect_negative():
    ev = _event([1.0, -5.0, 3.0])
    _, report = quality_control(ev)
    assert report.n_anomaly >= 1


def test_fill_missing_interpolation():
    ev = _event([1.0, None, 3.0], Q=[5.0, None, 7.0])
    filled = fill_missing(ev)
    assert abs(filled.P[1] - 2.0) < 1e-9
    assert abs(filled.Q[1] - 6.0) < 1e-9


def test_pass_when_clean():
    ev = _event([1.0, 2.0, 3.0])
    _, report = quality_control(ev)
    assert report.passed
