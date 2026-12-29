"""过程线绘图（水文过程线对比、集合预报置信区间）。"""

from __future__ import annotations

from pathlib import Path

import numpy as np

# matplotlib 后端设为 Agg（无显示环境）
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# 中文字体（Windows/Linux 常见中文字体，找不到则回退默认）
for _f in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "WenQuanYi Micro Hei"):
    try:
        matplotlib.rcParams["font.sans-serif"] = [_f]
        break
    except Exception:
        continue
matplotlib.rcParams["axes.unicode_minus"] = False


def plot_hydrograph(
    sim_Q: np.ndarray | list,
    obs_Q: np.ndarray | list | None = None,
    ensemble: dict | None = None,
    title: str = "洪水过程线",
    dt_hours: float = 6.0,
    out_path: str | Path | None = None,
) -> Path | None:
    """绘制过程线对比图（可叠加实测与集合预报置信区间）。

    ensemble: {"mean": [...], "low": [...], "high": [...]} 可选。
    """
    sim_Q = np.asarray(sim_Q, dtype=float)
    t = np.arange(sim_Q.size) * dt_hours

    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=110)

    if ensemble is not None:
        ax.fill_between(
            t, ensemble["low"], ensemble["high"],
            color="tab:blue", alpha=0.18, label="集合预报 5%~95% 置信区间",
        )
        ax.plot(t, ensemble["mean"], color="tab:blue", ls="--", lw=1.0, alpha=0.8,
                label="集合平均")

    ax.plot(t, sim_Q, color="tab:red", lw=1.4, label="预报流量")
    if obs_Q is not None:
        obs = np.asarray(obs_Q, dtype=float)
        mask = ~np.isnan(obs)
        ax.plot(t[mask], obs[mask], color="k", lw=1.2, label="实测流量", zorder=5)

    ax.set_xlabel("时间 (h)")
    ax.set_ylabel("流量 (m³/s)")
    ax.set_title(title)
    ax.legend(loc="best", fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()

    if out_path is not None:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, bbox_inches="tight")
        plt.close(fig)
        return out_path

    plt.close(fig)
    return None
