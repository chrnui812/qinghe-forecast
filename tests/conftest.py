"""pytest 公共 fixture。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qinghe.data.loader import load_data_package  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def data_package():
    """官方数据包（data/raw）。"""
    return load_data_package(ROOT / "data" / "raw")
