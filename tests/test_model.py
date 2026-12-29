"""新安江模型引擎单元测试（对齐官方 xaj_model.py 基准）。"""

from __future__ import annotations

import numpy as np

from qinghe.calibration.metrics import evaluate
from qinghe.model import XinAnJiang, XAJParams, XAJState

# 官方初值下的 DC 基准（xaj_model.py + params_initial.csv + events_index.csv）
OFFICIAL_BASELINE_DC = {
    "event1": 0.8187, "event2": 0.7495, "event3": 0.7363, "event4": 0.8098,
}


def _params_from_init() -> XAJParams:
    return XAJParams()  # 默认值即官方参数初值


def test_state_roundtrip():
    st = XAJState(WU=1, WL=2, WD=3, S=4, QS=5, QI=6, QG=7)
    assert XAJState.from_list(st.to_list()).to_list() == st.to_list()


def test_align_official_baseline(data_package):
    """用官方初值 + 官方初始状态，DC 必须对齐官方 xaj_model.py。"""
    params = _params_from_init()
    for ev in data_package.events:
        model = XinAnJiang(params, area_km2=data_package.basin.area_km2,
                           dt_hours=data_package.basin.dt_hours)
        st = XAJState.from_dict(ev.state0)
        r = model.run(ev.P, ev.EM, state0=st)
        dc = evaluate(np.asarray(ev.Q, float), r.Q).nse
        assert abs(dc - OFFICIAL_BASELINE_DC[ev.event_id]) < 1e-3, \
            f"{ev.event_id}: DC={dc:.4f} 偏离官方基准 {OFFICIAL_BASELINE_DC[ev.event_id]}"


def test_water_balance(data_package):
    """水量平衡校验：ΔW(张力水) = ΣP - ΣE - Σ(透水产流)。

    透水产流 = R - RIM - W_over（RIM 为不透水产流、W_over 为串层溢出，
    均直接进入地表径流，不参与张力水平衡）。
    注意：初始状态 WU 可能超过 WUM，模型会容错截断（min(WU, WUM)），
    故初始张力水取截断后的值。
    """
    ev = data_package.events[0]
    params = _params_from_init()
    model = XinAnJiang(params, area_km2=data_package.basin.area_km2,
                       dt_hours=data_package.basin.dt_hours)
    st = XAJState.from_dict(ev.state0)
    r = model.run(ev.P, ev.EM, state0=st)

    W0 = min(st.WU, params.WUM) + min(st.WL, params.WLM) + min(st.WD, params.WDM)
    dW = (r.state.WU + r.state.WL + r.state.WD) - W0
    lhs = float(np.sum(ev.P)) - float(r.E.sum()) - float((r.R - r.RIM - r.W_over).sum())
    assert abs(lhs - dW) < 1e-6, f"水量不平衡: lhs={lhs}, dW={dW}"


def test_positive_flow(data_package):
    ev = data_package.events[0]
    model = XinAnJiang(_params_from_init(), area_km2=data_package.basin.area_km2,
                       dt_hours=data_package.basin.dt_hours)
    r = model.run(ev.P, ev.EM, state0=XAJState.from_dict(ev.state0))
    assert np.all(r.Q >= 0)
    assert np.all(np.isfinite(r.Q))
