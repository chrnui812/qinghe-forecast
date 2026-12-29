#!/usr/bin/env python
"""生成二期总结报告（Word .docx）。"""

from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
REPO_URL = "https://github.com/chrnui812/qinghe-forecast"


def set_cn_font(run, size=None, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    if size:
        run.font.size = Pt(size)
    run.font.bold = bold


def add_para(doc, text, size=11, bold=False, align=None):
    p = doc.add_paragraph()
    if align:
        p.alignment = align
    run = p.add_run(text)
    set_cn_font(run, size, bold)
    return p


def add_heading(doc, text, level=1):
    h = doc.add_heading("", level=level)
    run = h.add_run(text)
    set_cn_font(run, size=16 if level == 1 else 13, bold=True)
    return h


def main() -> None:
    out_docx = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DIR / "二期总结报告_陈咪琪_2406050128.docx"

    doc = Document()
    # 封面
    add_para(doc, "二期总结报告", size=20, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc, "青河流域洪水预报系统", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc, "小组成员：陈咪琪（2406050128）", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc, f"代码仓库：{REPO_URL}", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()

    # 1 任务概述
    add_heading(doc, "1. 任务概述", 1)
    add_para(doc, "以一期新安江模型预报引擎为核心，交付一个可运行的「青河流域洪水预报系统」，"
                  "跑通「进 → 预报 → 出 → 产品签发」全流程，覆盖 UC1~UC5 五个核心用例与 M1~M5 功能模块。"
                  "这是一次“浓缩版真实项目”——需求、架构、测试、部署、答辩全流程走一遍，而不只是交代码。")

    # 2 系统架构
    add_heading(doc, "2. 系统架构", 1)
    add_para(doc, "技术栈：Python 3.12 · FastAPI · SQLAlchemy + SQLite · 前端静态页 · Docker Compose · pytest。")
    add_para(doc, "系统采用分层架构：")
    for line in ["model/         新安江（三水源，16 参数）模型引擎，逐场 DC 与官方参考实现一致",
                 "calibration/   SCE-UA 率定 + DC/RMSE/水量平衡指标 + 敏感性分析",
                 "data/          官方数据包读取 + 质控（缺测/负值/乱序）",
                 "db/            SQLite + SQLAlchemy ORM（场次/方案/预报/预警/留痕）",
                 "services/      预报流水线、实时校正、预警、集合预报、结果、方案、留痕、定时起报",
                 "api/           FastAPI 路由（UC1~UC5）",
                 "web/           预报工作台前端页面"]:
        add_para(doc, line, size=10)

    # 3 功能模块
    add_heading(doc, "3. 功能模块（M1~M5）", 1)
    mods = [
        ("M1 数据入库与质控", "读取官方数据包（basin_info / params_initial / events_index / events），质控后入库，"
                          "标记缺测（-999/空值）、负值、乱序三类问题。"),
        ("M2 预报流水线", "定时起报 + 调用模型服务产出过程线；含实时校正（同化实测流量滚动修正状态）、"
                      "预警推送（警戒/保证两级自动判别）、集合预报（官方 15 个降雨情景 + 5%~95% 置信区间）、Web 预报工作台。"),
        ("M3 结果管理", "预报列表查询、过程线对比图（可叠加实测与集合置信区间，PNG 输出）。"),
        ("M4 方案管理", "参数集版本化，方案的新建、激活、删除与切换。"),
        ("M5 留痕", "每次预报记录输入快照 + 参数版本 + 操作记录，可回放（回放与原始输出逐点一致，max_diff=0）。"),
    ]
    for title, desc in mods:
        add_para(doc, title, size=11, bold=True)
        add_para(doc, desc, size=10)

    # 4 用例
    add_heading(doc, "4. 核心用例（UC1~UC5）", 1)
    table = doc.add_table(rows=1, cols=3)
    table.style = "Light Grid Accent 1"
    for j, h in enumerate(["用例", "说明", "接口"]):
        table.rows[0].cells[j].text = h
    cases = [
        ("UC1 数据入库", "导入官方数据包并质控", "POST /api/data/import、GET /api/data/events"),
        ("UC2 执行预报", "执行预报流水线", "POST /api/forecasts、GET /api/forecasts/{id}"),
        ("UC3 结果查询", "预报列表与过程线图", "GET /api/results、GET /api/results/forecasts/{id}/hydrograph.png"),
        ("UC4 产品签发", "签发预报产品", "POST /api/products/{id}/issue、GET /api/products"),
        ("UC5 方案与留痕", "方案管理、留痕回放", "POST/GET/DELETE /api/plans、GET /api/audit、POST /api/audit/replay/{id}"),
    ]
    for c in cases:
        cells = table.add_row().cells
        for j, v in enumerate(c):
            cells[j].text = v
    add_para(doc, "另有 POST /api/calibration/run 将一期率定接入系统，自动生成并激活方案。")

    # 5 交付物清单
    add_heading(doc, "5. 交付物清单", 1)
    table = doc.add_table(rows=1, cols=3)
    table.style = "Light Grid Accent 1"
    for j, h in enumerate(["交付物", "内容", "位置"]):
        table.rows[0].cells[j].text = h
    items = [
        ("可运行系统", "Dockerfile + compose，一条命令拉起", "Dockerfile、docker-compose.yml"),
        ("文档包", "SRS / OpenAPI / README / 运维手册", "docs/"),
        ("代码仓库", "完整 Git 历史（6 次提交）+ CI 配置", ".github/workflows/ci.yml"),
        ("演示数据", "黄金数据集 + 测试报告（25 用例，覆盖率 86%）", "data/golden/、docs/测试报告.md"),
    ]
    for it in items:
        cells = table.add_row().cells
        for j, v in enumerate(it):
            cells[j].text = v

    # 6 关键实现
    add_heading(doc, "6. 关键实现", 1)
    for line in ["（1）模型对齐：引擎逐场 DC 与官方 xaj_model.py 一致（偏差 < 1e-3），保证口径正确。",
                 "（2）率定：SCE-UA 率定 event1~3，检验场 event4 DC = 0.9924（甲级 ≥ 0.90），水量平衡误差 -3.4%。",
                 "（3）留痕回放：预报存参数快照 + 初始状态快照，回放与原始输出逐点一致。",
                 "（4）集合预报：官方 15 个降雨情景（缩放 × 时移）并行，输出集合平均与 5%~95% 置信区间。",
                 "（5）定时起报：后台调度器按间隔（默认 6h）自动对最新场次起报。",
                 "（6）预警推送：警戒流量 500 / 保证流量 900 m³/s 两级判别，自动生成预警消息。"]:
        add_para(doc, line, size=10)

    # 7 运行方式
    add_heading(doc, "7. 运行方式", 1)
    add_para(doc, "方式一（Docker）：docker compose up --build，打开 http://localhost:8000。")
    add_para(doc, "方式二（本地）：双击 启动系统.bat，自动建环境、自动导入数据、自动打开浏览器。")
    add_para(doc, "启动后数据自动导入（4 场洪水），Web 界面即可执行预报、查看结果、签发产品、管理方案。")

    # 8 结论
    add_heading(doc, "8. 结论与答辩要点", 1)
    add_para(doc, "本系统以一期新安江模型引擎为核心，交付了可运行的洪水预报系统，覆盖 M1~M5 与 UC1~UC5，"
                  "具备定时起报、实时校正、预警推送、集合预报、方案管理、留痕回放等能力，并通过 Docker 一条命令部署、"
                  "CI 自动化测试、黄金数据集回归验证。")
    add_para(doc, "答辩要点：① 模型逐场对齐官方参考、检验 DC=0.9924；② 分层架构清晰；"
                  "③ 工程化完备（Docker/CI/单测/留痕回放/黄金数据集）。")

    # 附图
    png = OUT_DIR / "event4_hydrograph.png"
    if png.exists():
        add_heading(doc, "附：系统输出示例（检验场 event4 过程线对比）", 1)
        doc.add_picture(str(png), width=Inches(6.0))

    doc.save(out_docx)
    print(f"二期报告已生成: {out_docx}")


if __name__ == "__main__":
    main()
