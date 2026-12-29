# API 与用例说明（OpenAPI）

系统提供 REST 接口，运行时 Swagger 文档位于 `GET /docs`（由 FastAPI 自动生成 OpenAPI 规范）。

基础地址：`http://localhost:8000`

## 用例与接口映射

### UC1 数据入库与质控

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/data/import` | 导入数据包并质控入库 |
| GET  | `/api/data/events` | 场次列表（含质控摘要） |
| GET  | `/api/data/events/{event_id}` | 场次详情（P/E0/Q 及质控） |

`POST /api/data/import` 请求体：

```json
{ "source_dir": "data/raw" }
```

### UC2 执行预报

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/forecasts` | 执行一次预报 |
| GET  | `/api/forecasts/{forecast_id}` | 预报详情 |

`POST /api/forecasts` 请求体：

```json
{ "event_id": "E001", "plan_id": 1, "warning_level": 1500.0, "do_ensemble": true }
```

响应包含 `forecast_id`、`output_Q`、`obs_Q`、`metrics`、`alert`、`ensemble`（`mean/low/high`）。

### UC3 结果查询

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/results?event_id=&limit=` | 预报列表 |
| GET | `/api/results/forecasts/{forecast_id}` | 预报详情 |
| GET | `/api/results/forecasts/{forecast_id}/hydrograph.png` | 过程线对比图（PNG） |

### UC4 产品签发

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/products/{forecast_id}/issue` | 签发预报产品 |
| GET  | `/api/products` | 已签发产品列表 |
| GET  | `/api/products/{forecast_id}` | 产品详情 |

`POST .../issue` 请求体：`{ "reviewer": "值班员", "remark": "" }`

### UC5 方案管理与留痕回放

| 方法 | 路径 | 说明 |
|------|------|------|
| POST   | `/api/plans` | 新建方案 |
| GET    | `/api/plans` | 方案列表 |
| POST   | `/api/plans/{plan_id}/activate` | 激活方案 |
| DELETE | `/api/plans/{plan_id}` | 删除方案 |
| GET    | `/api/audit?entity_id=` | 留痕记录 |
| POST   | `/api/audit/replay/{forecast_id}` | 回放预报并校验一致性 |

## 响应示例（预报）

```json
{
  "forecast_id": "a1b2c3d4e5f6",
  "event_id": "E001",
  "status": "issued",
  "metrics": { "NSE": 0.99, "RMSE": 28.4, "VolumeError%": -5.7 },
  "alert": { "triggered": true, "level": "warning", "peak_value": 1102.0 },
  "output_Q": [12.0, 12.3, ...],
  "obs_Q": [12.1, 12.2, ...],
  "ensemble": { "mean": [...], "low": [...], "high": [...] }
}
```

## 错误处理

- `400` 数据包加载失败、参数错误。
- `404` 场次/预报/方案不存在。
- 业务异常统一返回 `{ "detail": "错误信息" }`。
