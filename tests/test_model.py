"""新安江模型引擎单元测试。"""

from __future__ import annotations

import numpy as np

from qinghe.model import XinAnJiang, XAJParams, XAJState, default_initial_state


def test_run_returns_correct_shape():
    m = XinAnJiang(XAJParams())
    P = np.zeros(120)
    E0 = np.full(120, 0.1)
    r = m.run(P, E0, area_km2=100.0)
    assert r.Q.shape == (120,)
    assert r.QS.shape == (120,)
    assert np.all(np.isfinite(r.Q))


def test_no_rain_decays_baseflow():
    m = XinAnJiang(XAJParams())
    P = np.zeros(200)
    E0 = np.full(200, 0.05)
    st = XAJState(WU=10, WL=40, WD=40, S=10, QI=2.0, QG=5.0)
    r = m.run(P, E0, state0=st, area_km2=100.0)
    # 无降水时流量应单调衰减（地下水消退）
    assert r.Q[-1] < r.Q[0]


def test_rain_produces_hydrograph():
    m = XinAnJiang(XAJParams())
    P = np.zeros(200)
    P[40:60] = 5.0
    E0 = np.full(200, 0.1)
    r = m.run(P, E0, area_km2=100.0)
    assert r.Q.max() > 0
    # 洪峰出现在降雨之后
    assert np.argmax(r.Q) >= 40


def test_water_balance():
    """总产流 ≈ 降水 - 蒸散发 - 张力水蓄量变化（水量平衡校验）。"""
    m = XinAnJiang(XAJParams())
    n = 300
    P = np.zeros(n)
    P[50:90] = 3.0
    E0 = np.full(n, 0.1)
    st0 = default_initial_state(m.params)
    r = m.run(P, E0, state0=st0, area_km2=100.0)

    # 总产流 = 各水源产流之和
    R_sum = r.R.sum()
    # 水量平衡：ΔW = P - E - R
    dW = r.state.WU + r.state.WL + r.state.WD - (st0.WU + st0.WL + st0.WD)
    lhs = P.sum() - r.E.sum() - R_sum
    assert abs(lhs - dW) < 1e-6, f"水量不平衡: lhs={lhs}, dW={dW}"


def test_state_roundtrip():
    st = XAJState(WU=1, WL=2, WD=3, S=4, QI=5, QG=6)
    st2 = XAJState.from_list(st.to_list())
    assert st.to_list() == st2.to_list()
