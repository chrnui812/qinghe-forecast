#!/usr/bin/env python
"""生成合成示例数据包到 data/sample（可复现）。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qinghe.data.synthetic import generate_events, write_package  # noqa: E402


def main() -> None:
    out_dir = Path(__file__).resolve().parents[1] / "data" / "sample"
    events, basin = generate_events()
    write_package(out_dir, events, basin)
    print(f"已生成 {len(events)} 场洪水 -> {out_dir}")
    print(f"流域面积: {basin['area_km2']} km2, 预警阈值: {basin['warning_level']:.2f} m3/s")


if __name__ == "__main__":
    main()
