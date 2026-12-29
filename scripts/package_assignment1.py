#!/usr/bin/env python
"""打包一期作业交付物为 zip。"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "一期作业_陈咪琪_2406050128"
STAGE = ROOT / "build" / NAME

# 一期相关的源码模块
SRC_FILES = [
    "src/qinghe/model/__init__.py",
    "src/qinghe/model/parameters.py",
    "src/qinghe/model/xaj.py",
    "src/qinghe/calibration/__init__.py",
    "src/qinghe/calibration/metrics.py",
    "src/qinghe/calibration/sceua.py",
    "src/qinghe/calibration/calibrator.py",
    "src/qinghe/data/__init__.py",
    "src/qinghe/data/schema.py",
    "src/qinghe/data/loader.py",
    "src/qinghe/data/quality.py",
]

TESTS = ["conftest.py", "test_model.py", "test_calibration.py", "test_metrics.py", "test_quality.py"]

DATA_FILES = [
    "basin_info.csv", "params_initial.csv", "events_index.csv",
    "防汛特征值.csv", "集合预报情景.csv",
]


def copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main() -> None:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)

    # 报告
    copy(ROOT / "outputs" / "实践报告_陈咪琪_2406050128.docx", STAGE / "实践报告_陈咪琪_2406050128.docx")
    copy(ROOT / "docs" / "实践报告.md", STAGE / "实践报告.md")

    # 源码
    for f in SRC_FILES:
        copy(ROOT / f, STAGE / f)

    # 脚本
    copy(ROOT / "scripts" / "run_calibration.py", STAGE / "scripts" / "run_calibration.py")

    # 测试
    for t in TESTS:
        copy(ROOT / "tests" / t, STAGE / "tests" / t)

    # 数据（复现率定所需）
    for d in DATA_FILES:
        copy(ROOT / "data" / "raw" / d, STAGE / "data" / d)
    for i in range(1, 5):
        copy(ROOT / "data" / "raw" / "events" / f"event{i}.csv", STAGE / "data" / "events" / f"event{i}.csv")

    # 结果（过程线图 + 报告 JSON）
    for i in range(1, 5):
        copy(ROOT / "outputs" / f"event{i}_hydrograph.png", STAGE / "outputs" / f"event{i}_hydrograph.png")
    copy(ROOT / "outputs" / "calibration_report.json", STAGE / "outputs" / "calibration_report.json")

    # 依赖 + 运行说明
    copy(ROOT / "requirements.txt", STAGE / "requirements.txt")
    (STAGE / "README.md").write_text(
        "# 一期作业：青河流域新安江模型洪水预报引擎\n\n"
        "小组成员：陈咪琪（2406050128）\n\n"
        "## 交付物清单\n"
        "- 实践报告_陈咪琪_2406050128.docx（正式报告）\n"
        "- src/ 新安江模型引擎与率定代码（model / calibration / data）\n"
        "- scripts/run_calibration.py 一键率定→检验→过程线图\n"
        "- tests/ 单元测试\n"
        "- outputs/ 4 场过程线对比图与率定结果 JSON\n\n"
        "## 复现方式\n\n"
        "```bash\n"
        "pip install -r requirements.txt\n"
        "python scripts/run_calibration.py data\n"  # 率定→检验→敏感性分析→绘图
        "pytest\n"
        "```\n\n"
        "## 结果摘要\n"
        "- 率定场（event1~3）DC 均值 0.991；检验场 event4 DC = 0.9924（甲级 ≥ 0.90）\n"
        "- 水量平衡校验通过；敏感性分析（WLM 最敏感）与异参同效讨论见报告\n",
        encoding="utf-8",
    )

    # 打包 zip
    out_zip = ROOT.parent / f"{NAME}.zip"
    if out_zip.exists():
        out_zip.unlink()
    shutil.make_archive(str(out_zip.with_suffix("")), "zip", root_dir=STAGE.parent, base_dir=NAME)

    shutil.rmtree(ROOT / "build")
    print(f"打包完成: {out_zip}")


if __name__ == "__main__":
    main()
