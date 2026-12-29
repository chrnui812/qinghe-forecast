"""pytest 公共 fixture。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qinghe.data.schema import FloodEvent  # noqa: E402
from qinghe.data.synthetic import generate_events  # noqa: E402


@pytest.fixture(scope="session")
def synthetic_events() -> list[FloodEvent]:
    """固定种子的合成洪水场次。"""
    events, basin = generate_events(n_calib=4, n_valid=1, seed=42)
    return [FloodEvent(**e) for e in events], basin
