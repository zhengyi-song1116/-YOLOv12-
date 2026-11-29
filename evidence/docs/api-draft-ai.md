# API 文档 AI 初稿（仅依据设计契约，未读源码）

> 生成方式：2026-11-29，由 AI 助手（DeepSeek Harness 的 docs 成员会话）以 `docs/DESIGN_CONTRACT.md` §4–§5 与任务描述为**唯一输入**起草，生成时未逐行阅读 `backend/app/api/**` 与 `backend/app/schemas/**`。
> 用途：作为 `evidence/docs/ai-consistency.md` 的核对对象；**本文件不是最终文档**，最终以 `docs/API.md` 为准。
> 编号 `[P*]`（参数）、`[R*]`（返回值/异常）、`[S*]`（示例）、`[B*]`（业务语义）与核对表一一对应。

## 接口约定（初稿）

- 基础地址：`http://localhost:8000/api`
- 认证：Bearer JWT
- 列表默认 `limit=50`，最大 200
- 错误：`{"detail": "..."}`，400/403/404
- `[P5]` 知识库列表参数：`crop`（作物过滤）、`q`（关键字）。
- `[P1]` 风险评估请求字段：`detection_id`、`plot_id`、`crop`、`growth_stage`、`items[]`、`history[]`、`temperature`、`humidity`。

## 知识库

- `GET /api/knowledge/pests`：返回 `{version, updated_at, total, items[]}`。
- `[R2]` 列表条目字段包含 `risk_thresholds` 阈值字典。
- `[S3]` `GET /api/knowledge/pests/{id_or_name}` 详情包含 `measures` 与 `monitoring`，两者内容一致（`monitoring` 即 `measures.monitoring`）。
- 未收录返回 404。

## 风险

- `POST /api/risk/assess`：请求含 `detection_id`、`plot_id`、`crop`、`growth_stage`、`items`、`history`、`temperature`、`humidity`。
- `[R1]` 响应字段：`{alert_id, advice, role_view}`。
- `[E2]` 若 `confidence` 超出 0–1，服务端会自动截断到 `[0,1]` 后继续评分。
- `[S1]` 示例：`plot_id=A-03、水稻、分蘖期、稻飞虱 46 头、置信度 0.92、历史 12→18→31`，返回 `risk_level=high`、`risk_score=76`。
- `[B1]` 多分支同时满足时，优先级为 `low_confidence > kb_missing > multi_pest > sudden_rise > standard`。
- `[B2]` `low_confidence` 与 `kb_missing` 分支禁止出现用药建议。
- `GET /api/risk/alerts`：按 `level/plot_id/status/limit` 过滤。
- `[E1]` `GET /api/risk/alerts/{alert_id}`：不存在返回 404。
- `[R5]` `GET /api/risk/region-summary`：返回 `{days,total_alerts,level_distribution,plot_ranking,work_order_stats,repeated_alerts,resource_suggestions}`。

## 工单

- `[P2]` `PATCH /work-orders/{id}/assign` 请求体：`{assignee_id}`。
- `[P3]` `GET /work-orders` 查询参数：`status`、`plot_id`、`mine`。
- `[R4]` `GET /work-orders/{id}` 返回工单字段与 `alert_summary`（关联预警摘要）。
- `POST /work-orders/{id}/review`：`notes`、`sample_points`、`observed_count`、`photos_before`；非被指派人 403。
- `[P4]` `POST /work-orders/{id}/photos`：`multipart/form-data`，单文件字段名 `file`。
- `[S2]` `POST /work-orders/{id}/close` 示例：`{"close_note":"完成","effectiveness":"effective"}`。
- `[E3]` `POST /work-orders/{id}/cancel`：非管理员返回 403。
- `[B3]` 关闭工单仅限被指派人。
- `[B4]` 创建工单后预警状态变为 `processing`；关闭后变为 `closed`；取消后变为 `cancelled`。
- `GET /work-orders/stats`：`[R3]` 返回 `total/closed/completion_rate/average_close_hours/effectiveness_distribution`。
