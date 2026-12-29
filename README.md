# 青河流域洪水预报系统

基于**新安江（三水源，v2）模型**的洪水预报系统，是《领域软件工程》课程大作业的完整交付。

- **一期（引擎）**：新安江模型预报引擎 + 参数率定（SCE-UA）+ 精度评价（DC/RMSE/水量平衡）+ 敏感性分析与异参同效讨论。
- **二期（系统）**：以一期引擎为核心的可运行系统，覆盖 **M1~M5** 与 **UC1~UC5**，跑通「数据入库 → 预报 → 结果查询 → 产品签发」全流程。

## 流域与模型口径

- 流域面积 F = **2000 km²**，时段长 Δt = **6 h**（换算系数 U = 92.6）。
- 16 个模型参数：`K, WUM, WLM, WDM, C, B, IM, SM, EX, KI, KG, CS, CI, CG, KE, X`。
- 汇流：地表/壤中/地下三水源均为线性水库；出口流量经马斯京根河道演算。
- 4 场洪水：event1~3 率定，event4 检验。

## 功能模块（M1~M5）

| 模块 | 说明 |
|------|------|
| M1 数据入库与质控 | 读取官方数据包、入库存储、缺测/负值/乱序标记 |
| M2 预报流水线 | 定时起报、调用模型服务；含实时校正、预警推送、集合预报（15 情景）、Web 界面 |
| M3 结果管理 | 预报列表查询、过程线对比图（可叠加实测与置信区间） |
| M4 方案管理 | 参数集版本化、方案增删与切换 |
| M5 留痕 | 每次预报可回放（输入快照 + 版本 + 操作记录） |

## 快速开始

### 方式一：Docker（一条命令拉起）

```bash
docker compose up --build
# 打开 http://localhost:8000
```

### 方式二：本地运行

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows；Linux/Mac 用 source .venv/bin/activate
pip install -e ".[dev]"

uvicorn qinghe.api.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后：

- Web 预报工作台：<http://localhost:8000/>
- 交互式 API 文档（OpenAPI）：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health>

## 数据包

官方「青河流域数据包-学生版」已放入 `data/raw/`：

```
data/raw/
├── basin_info.csv          # 流域信息（面积/时段长/泰森权重）
├── params_initial.csv      # 16 个参数初值与参考范围
├── events_index.csv        # 4 场洪水索引（含初始状态、用途）
├── events/event1~4.csv     # 每场 40 时段：6 站雨量/面雨量/蒸发皿/实测流量
├── 防汛特征值.csv           # 警戒 500 / 保证 900 m³/s
├── 集合预报情景.csv         # 15 个降雨情景（缩放 × 时移）
└── xaj_model.py / data_validator.py  # 官方参考实现与校验器
```

导入数据（Web 界面「数据入库」或 API）：

```bash
curl -X POST http://localhost:8000/api/data/import -H "Content-Type: application/json" \
  -d '{"source_dir": "data/raw"}'
```

## 一期流程（率定 → 检验 → 报告）

```bash
python scripts/run_calibration.py [数据包目录] [输出目录]
```

产出：率定参数、各场 DC/RMSE、检验场误差分析、敏感性分析、过程线对比图（`outputs/`）。

实测结果：率定场 DC 均值 **0.991**，检验场 event4 **DC = 0.9924（甲级 ≥0.90）**。

## 测试与覆盖率

```bash
pytest --cov=qinghe --cov-report=term-missing
```

## 目录结构

```
src/qinghe/
├── model/          # 新安江模型引擎（对齐官方 xaj_model.py）
├── calibration/    # SCE-UA 率定 + DC/RMSE/水量平衡 + 敏感性分析
├── data/           # 官方数据包读取 + 质控(M1)
├── db/             # SQLite + SQLAlchemy ORM
├── services/       # 预报/校正/预警/集合/结果/方案/留痕 业务服务
├── api/            # FastAPI 应用与路由（UC1~UC5）
└── web/            # 预报工作台前端
docs/               # SRS / OpenAPI / 运维手册 / 实践报告
tests/              # 单元与集成测试
```

## 文档

- [软件需求规格说明 SRS](docs/SRS.md)
- [API 与用例说明（OpenAPI）](docs/OpenAPI.md)
- [运维手册](docs/运维手册.md)
- [一期实践报告](docs/实践报告.md)
