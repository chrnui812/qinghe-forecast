# 青河流域洪水预报系统

基于**新安江（三水源）模型**的洪水预报系统，是《领域软件工程》课程大作业的完整交付：

- **一期（引擎）**：新安江模型预报引擎 + 参数率定（SCE-UA）+ 精度评价（DC/RMSE/水量平衡）+ 敏感性分析与异参同效讨论。
- **二期（系统）**：以一期引擎为核心的可运行系统，覆盖 **M1~M5** 与 **UC1~UC5** 五个核心用例，跑通「数据入库 → 预报 → 结果查询 → 产品签发」全流程。

## 功能模块（M1~M5）

| 模块 | 说明 |
|------|------|
| M1 数据入库与质控 | 读取数据包、入库存储、缺测/异常标记 |
| M2 预报流水线 | 定时起报、调用模型服务；含实时校正、预警推送、集合预报、Web 界面 |
| M3 结果管理 | 预报列表查询、过程线对比图（可叠加实测） |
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
# 需要 Python 3.10+
python -m venv .venv
.venv/Scripts/activate            # Windows；Linux/Mac 用 source .venv/bin/activate
pip install -e ".[dev]"

# 生成示例数据（无真实数据包时）
python scripts/generate_sample_data.py

# 启动服务
uvicorn qinghe.api.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后：

- Web 预报工作台：<http://localhost:8000/>
- 交互式 API 文档（OpenAPI）：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health>

## 数据包格式

真实数据包（随课发放）放到 `data/raw/`：

```
data/raw/
├── basin.json          # 流域信息（名称/面积/时间步长/预警阈值/参数初值）
└── events/
    ├── 20160601.json   # 每场洪水一个文件：P(降水) / E0(蒸散发) / Q(实测流量)
    └── ...
```

`basin.json` 示例：

```json
{
  "name": "青河流域",
  "area_km2": 1240.0,
  "dt_hours": 1.0,
  "warning_level": 1500.0,
  "params": { "K": 1.0, "WUM": 20.0, "WLM": 80.0 }
}
```

场次文件示例（P/E0/Q 等长，缺测填 `null`）：

```json
{ "event_id": "20160601", "start_time": "2016-06-01T00:00:00",
  "P": [0.0, 2.3, 5.1], "E0": [0.1, 0.1, 0.2], "Q": [12.0, 12.1, 13.0] }
```

导入数据（Web 界面或 API）：

```bash
curl -X POST http://localhost:8000/api/data/import -H "Content-Type: application/json" \
  -d '{"source_dir": "data/raw"}'
```

## 一期流程（率定 → 检验 → 报告）

```bash
python scripts/run_calibration.py [数据包目录] [输出目录]
```

产出：率定参数、各场 NSE/RMSE、检验场误差分析、敏感性分析、过程线对比图（`outputs/`）。

## 测试与覆盖率

```bash
pytest --cov=qinghe --cov-report=term-missing
```

## 目录结构

```
src/qinghe/
├── model/          # 新安江模型引擎（蒸散发/产流/水源划分/汇流）
├── calibration/    # SCE-UA 率定 + DC/RMSE/水量平衡 + 敏感性分析
├── data/           # 数据包读取 + 质控(M1) + 合成数据生成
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
