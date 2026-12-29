# 黄金数据集

`golden_baseline.json` 为青河流域洪水预报系统的黄金数据集（golden baseline），
用于回归测试与演示。

## 内容

- `params_initial`：官方参数初值（16 个）
- `dc_baseline`：官方参考实现（`xaj_model.py`）初值下的 4 场 DC 基准
- `events`：每场洪水的
  - `state0`：官方初始状态（WU/WL/WD/S/QS/QI/QG）
  - `P` / `EM`：输入（面雨量 / 蒸发皿蒸发）
  - `Q_obs`：实测流量（含约 3% 观测噪声）
  - `Q_golden`：黄金输出（官方初值正向模拟的流量过程）

## 生成方式

```bash
python scripts/generate_golden.py data/raw
```

本系统引擎与官方 `xaj_model.py` 逐场 DC 一致（偏差 < 1e-3），
故黄金输出可直接用于校验任意实现是否正确。
