# API 参考（知识增强虫情闭环）

> 维护者：docs 成员。事实来源：`backend/app/api/{knowledge,risk,work_orders}.py`、`backend/app/schemas/{knowledge,risk,work_order}.py`、`backend/app/core/roles.py`、`backend/app/domain/**`（逐项核对，2026-11-29）。
> 只记录**代码实际行为**；与 `docs/DESIGN_CONTRACT.md` 不一致之处集中在 §9「已知实现差异」，不按契约臆造。
> 自动生成的 OpenAPI 文档：后端启动后访问 `http://localhost:8000/docs`；本文件补充业务语义、角色投影与可复制的 curl。

## 1. 接口约定

| 项 | 约定 |
|---|---|
| 基础地址 | `http://localhost:8000/api`（开发环境；前端默认 `VITE_API_URL` 同值） |
| 认证 | JWT Bearer。先 `POST /api/auth/login` 取 `access_token`，后续请求带 `Authorization: Bearer <token>` |
| 内容类型 | JSON 接口 `application/json`；照片上传 `multipart/form-data` |
| 成功状态码 | 新增接口统一返回 **200**（创建工单也是 200，不是 201）；认证登出为 204 |
| 错误格式 | `{"detail": "<中文说明>"}`；未捕获异常为 FastAPI 默认 500 |
| 列表排序 | 预警、工单均按 `created_at` 倒序；默认 `limit=50`，最大 200 |
| 列表 `total` | 等于**本次返回条数**（`len(items)`），不是全库总数 |
| 时间 | ISO 8601 字符串；数据库 `timestamptz`；业务计算使用 UTC |
| 角色 | `user`（农户）/ `operator`（操作员）/ `expert`（农技专家）/ `admin`（管理员）；`is_superuser=True` 视为 `admin` |
| 静态文件 | `backend/app/static/` 挂载在 `/api/static`；处置照片 URL 形如 `/api/static/disposal/<order_id>/<file>` |

### 1.1 认证接口（既有，供本文件 curl 使用）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 表单 `username=<邮箱>&password=<密码>`，返回 `{"access_token":"...","token_type":"bearer"}` |
| POST | `/api/auth/logout` | Bearer 认证，返回 204 |
| POST | `/api/auth/register` | 注册，JSON：`email`、`password`、`username`；新用户 `role=user` |
| GET | `/api/users/me` | 当前用户信息（含 `role`） |

> 登录路径由 fastapi-users 14.0.1 的认证路由决定，实测为 `/api/auth/login`（`app/core/users.py:90-105` + `app/api/api.py:8-12`）。

### 1.2 角色与可见范围（新增接口）

| 能力 | user | operator | expert | admin |
|---|---|---|---|---|
| 知识库查询 | ✅ | ✅ | ✅ | ✅ |
| 风险评估 `POST /risk/assess` | ✅ | ✅ | ✅ | ✅ |
| 预警列表/详情 | 仅自己创建 | 全部 | 全部 | 全部 |
| 区域汇总 `GET /risk/region-summary` | ❌ 403 | ✅ | ❌ 403 | ✅ |
| 创建工单 | ❌ 403 | ✅（不能直接指派） | ✅ | ✅ |
| 指派工单 | ❌ | ❌ 403 | ✅ | ✅ |
| 现场复核 / 上传照片 | ❌ | 仅被指派人 | 仅被指派人 | 仅被指派人（未指派时 403） |
| 关闭工单 | ❌ | 仅被指派人 | 仅被指派人 | ✅ 可关闭任意工单（无需被指派） |
| 取消工单 | ❌ | ❌ 403 | ❌ 403 | ✅ |
| 工单统计 | ❌ 403 | ✅ | ✅ | ✅ |

## 2. 知识库接口

数据源：`backend/data/pest_knowledge.json`（版本 1.0.0，27 条）。名称检索忽略大小写、空格、下划线与连字符（`normalize_name`）。

### GET `/api/knowledge/pests`

权限：任意登录用户。返回知识库条目摘要，可按作物与关键字过滤。

| 查询参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `crop` | string | 否 | 精确匹配条目的 `crops` 数组（如 `水稻`） |
| `q` | string | 否 | 不区分大小写的子串匹配，范围：`id/name/display_name/aliases/model_labels/symptoms` |

响应字段（`KnowledgeListResponse`）：`version`、`updated_at`、`total`、`items[]`；`items` 为 `KnowledgeEntrySummary`：`id`、`name`、`display_name`、`aliases`、`crops`、`hazard_weight`、`symptoms`、`thresholds`（即风险阈值字典）、`model_labels`。

```bash
curl -s "http://localhost:8000/api/knowledge/pests?crop=水稻&q=稻飞虱" \
  -H "Authorization: Bearer $TOKEN"
```

```json
{
  "version": "1.0.0",
  "updated_at": "2026-11-29",
  "total": 1,
  "items": [
    {
      "id": "rice_planthopper",
      "name": "稻飞虱",
      "display_name": "稻飞虱",
      "aliases": ["褐飞虱", "白背飞虱", "灰飞虱", "rice planthopper", "brown planthopper", "white-backed planthopper"],
      "crops": ["水稻"],
      "hazard_weight": 1.3,
      "symptoms": "成虫和若虫群集于稻丛基部刺吸汁液……",
      "thresholds": {"default": 22.0, "水稻": 22.0},
      "model_labels": ["rice planthopper", "brown planthopper"]
    }
  ]
}
```

错误：`401` 未认证。

### GET `/api/knowledge/pests/{id_or_name}`

权限：任意登录用户。按 `id`、中文名、显示名、别名或模型标签查询单条详情；路径参数需 URL 编码（中文可直接传，HTTP 客户端会编码）。

响应：摘要字段 + `high_incidence`（`description/temp/humidity/season`）、`risk_thresholds`、`stage_risk`、`measures`（`immediate/short_term/escalation/monitoring`）、`monitoring`（`recheck_after_hours/sample_points/upgrade_if_count_above`）、`cautions[]`、`sources[]`。

```bash
curl -s "http://localhost:8000/api/knowledge/pests/rice_planthopper" \
  -H "Authorization: Bearer $TOKEN"
```

```json
{
  "id": "rice_planthopper",
  "name": "稻飞虱",
  "display_name": "稻飞虱",
  "aliases": ["褐飞虱", "rice planthopper"],
  "crops": ["水稻"],
  "hazard_weight": 1.3,
  "symptoms": "成虫和若虫群集于稻丛基部刺吸汁液……",
  "thresholds": {"default": 22.0, "水稻": 22.0},
  "model_labels": ["rice planthopper", "brown planthopper"],
  "high_incidence": {
    "description": "高温高湿、田间郁闭、偏施氮肥的稻田易暴发……",
    "temp": [22, 30],
    "humidity": [80, 95],
    "season": "长江中下游 7-9 月为主害期，华南可提早至 6 月"
  },
  "risk_thresholds": {"default": 22.0, "水稻": 22.0},
  "stage_risk": {"苗期": 1.0, "分蘖期": 1.2, "拔节期": 1.1, "抽穗期": 1.0, "灌浆期": 0.9, "成熟期": 0.7},
  "measures": {
    "immediate": ["立即排水晒田或保持浅水层……"],
    "short_term": ["每 2-3 天调查一次稻丛基部虫量……"],
    "escalation": ["连续两次调查虫量仍高于防治指标……"],
    "monitoring": {"recheck_after_hours": 24, "sample_points": 5, "upgrade_if_count_above": 80}
  },
  "monitoring": {"recheck_after_hours": 24, "sample_points": 5, "upgrade_if_count_above": 80},
  "cautions": ["化学防治须遵循当地植保部门指导与农药标签……"],
  "sources": [
    {"type": "knowledge_base", "title": "害虫知识库：稻飞虱-水稻分蘖期风险规则"},
    {"type": "extension", "title": "全国农业技术推广服务中心：水稻稻飞虱测报调查规范"}
  ]
}
```

错误：
- `401` 未认证；
- `404` 未收录：`{"detail": "知识库未收录该害虫：<id_or_name>"}`。

## 3. 风险预警接口

### POST `/api/risk/assess`

权限：任意登录用户。执行风险评估、生成建议卡、持久化 `RiskAlert` 并返回。

请求体（`AssessRequest`）：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `plot_id` | string | 是 | 地块编号，空白 → 400 |
| `crop` | string | 是 | 作物，空白 → 400 |
| `growth_stage` | string | 是 | 生育期，空白 → 400 |
| `items` | array | 否* | 手工检测项：`pest_name`、`count`（≥0 整数）、`confidence`（0–1 浮点） |
| `detection_id` | string | 否 | 检测记录 ID，**必须是字符串**（如 `"101"`；JSON number 会被 Pydantic 拒绝为 422）。提供时读取 `Detection.results` 并聚合，与 `items` **合并**（同名害虫数量相加、置信度按数量加权） |
| `history` | array | 否 | `[{date:"YYYY-MM-DD", count:int}]`；按日期升序、忽略未来日期、负数 → 400 |
| `temperature` | float | 否 | 温度（℃），用于环境因子与原因说明 |
| `humidity` | float | 否 | 相对湿度（%），同上 |

\* `items` 为空时，必须提供可解析出检测项的 `detection_id`，否则 400。

响应（`AssessResponse`）：`alert_id`、`advice`、`role_view`、`assessment`。**完整真实样例**（由 domain 函数实际生成，`alert_id` 为占位 UUID）见 [`evidence/docs/api-sample-risk-assess.json`](../evidence/docs/api-sample-risk-assess.json)。核心结构：

- `advice`：固定字段 + 6 分区 + 分支 + 因子/趋势 + LLM 增强状态。
  - 固定字段：`detection_id`、`pest_name`、`count`、`confidence`、`crop`、`growth_stage`、`plot_id`、`risk_level`、`risk_level_label`、`risk_score`、`risk_reasons[]`、`immediate_actions[]`、`short_term_actions[]`、`monitoring_plan{}`、`escalation[]`、`sources[]`、`disclaimer`。
  - `sections`：6 个键 `risk_judgment`、`immediate_actions`、`short_term_actions`、`monitoring_plan`、`escalation`、`evidence_and_records`，每个值为 `{title, items[], summary, ...}`；`monitoring_plan` 还含 `recheck_after_hours/sample_points/upgrade_if_count_above/plot_id/crop/growth_stage`，`evidence_and_records` 还含 `sources/work_order_id/photos_before/photos_after/feedback`。
  - `branch`：`standard | low_confidence | kb_missing | multi_pest | sudden_rise`（优先级见 §3.1）。
  - `priority_list[]`：多害虫时 `{priority, pest_name, risk_level, risk_level_label, risk_score, risk_priority}`，否则为空数组。
  - `factor_breakdown`：主害虫因子明细（`threshold/density_ratio/density_score/trend_rate/trend_score/stage_factor/stage_score/env_score/hazard_weight/hazard_score/raw_score/confidence_factor/contributions`）。
  - `trend_series[]`：`[{date,count}]`。
  - `work_order_id`：评估阶段固定为 `null`（由创建工单接口回填到工单，不回写建议卡）。
  - `expert_notes`、`llm_status`、`llm_provider`、`llm`：LLM 增强结果。`llm.status ∈ llm | fallback_no_key | fallback_error`；`llm.provider ∈ deepseek | template`；`llm.error` 为脱敏错误或 `null`；成功时 `llm` 还含 `latency_ms/usage{prompt_tokens,completion_tokens,total_tokens}`。
- `role_view`：按当前登录角色投影（`farmer/operator/expert/admin`），见 §3.2。
- `assessment`：整体评估明细（`plot_id/crop/growth_stage/level/level_label/score/priority/reasons/trend_series/kb_matched/kb_missing/low_confidence/multi_pest/sudden_rise/temperature/humidity/items[]`），`items` 为每个害虫的完整评估（含 `factor_breakdown`）。

```bash
curl -s -X POST "http://localhost:8000/api/risk/assess" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "plot_id": "A-03",
    "crop": "水稻",
    "growth_stage": "分蘖期",
    "items": [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
    "history": [
      {"date": "2026-11-22", "count": 12},
      {"date": "2026-11-24", "count": 18},
      {"date": "2026-11-26", "count": 31}
    ],
    "temperature": 28.0,
    "humidity": 85.0
  }'
```

上述输入的真实结果（节选）：`risk_level=severe`、`risk_score=98`、`branch=sudden_rise`、`monitoring_plan={recheck_after_hours:12, sample_points:5, upgrade_if_count_above:80}`、`sources` 共 3 条（2 条知识库 + 1 条历史记录）。`risk_reasons` 实际包含：

```text
近 3 次检测数量分别为 12、18、31，呈持续上升趋势
检测数量为 46，超过知识库阈值 22 的 2.1 倍
近 7 天数量增长 158%
当前处于分蘖期，属于高风险生育阶段（生育期系数 1.2）
当前温度 28℃、相对湿度 85% 处于高发区间（22-30℃、80-95%）
```

错误：
- `400`：`items` 为空且无有效检测项、`plot_id/crop/growth_stage` 空白、害虫名称为空、`检测数量不能为负数`、`识别置信度必须在 0 到 1 之间`、`历史检测数量不能为负数`、阈值/评分输入非法（`RiskInputError`/`ValueError`）；
- `404`：`detection_id` 不存在或不是数字（`{"detail": "检测记录不存在"}`）；
- `401`：未认证。

#### 3.1 5 类分支与优先级

| 分支 | 触发条件 | 关键行为 |
|---|---|---|
| `kb_missing` | 任一害虫未被知识库收录 | 立即处置第一条为“采集样本送检并上传清晰图片”；`sources` 增加“知识库未收录该害虫”；禁止用药建议 |
| `low_confidence` | 主害虫（风险分最高）置信度 < 0.5 | 立即处置第一条“先由农技人员确认害虫种类”；明确写出“当前识别置信度较低”；禁止用药建议 |
| `multi_pest` | 检出 ≥2 种害虫 | `priority_list` 按风险分降序；风险研判列出“优先级 N：害虫，等级”；以主害虫为主，其余给复查要求 |
| `sudden_rise` | `trend_rate >= 0.5` 或连续 3 次上升 | 风险研判与立即处置首条写入“近 3 次检测数量分别为 …，呈持续上升趋势” |
| `standard` | 以上都不满足 | 输出完整 6 部分 |

同时满足多个分支时，`kb_missing > low_confidence > multi_pest > sudden_rise > standard`（`domain/advice.py:119-129`）。复查时长按等级：低 72h、中 48h、高 24h、严重 12h；采样点与升级阈值来自知识库 `measures.monitoring`。

#### 3.2 角色投影（`role_view`）

| 角色 | `role` 字段 | `detail_level` | `visible_sections` | 额外字段 |
|---|---|---|---|---|
| user | `farmer` | `brief` | risk_judgment、immediate_actions、monitoring_plan、escalation | 顶层 `immediate_actions`、`monitoring_plan`、`escalation`；`risk_judgment` 的 `items` 清空，仅保留 `pest_name/risk_level/risk_score/summary` |
| operator | `operator` | `field` | risk_judgment、immediate_actions、short_term_actions、monitoring_plan、evidence_and_records | `field_tasks{plot_id,sample_points,recheck_after_hours,photo_requirements[]}` |
| expert | `expert` | `full` | 全部 6 部分 | `factor_breakdown`、`trend_series`、`sources`、`priority_list`、`work_order_id` |
| admin | `admin` | `full` | 全部 6 部分 | expert 全部字段 + `admin_notes[]`（区域汇总入口、重复预警提示、资源调度提示） |

`role_view` 另含 `source_role`、`branch`、`disclaimer`。

### GET `/api/risk/alerts`

权限：登录用户。`user` 只能看自己创建的；其他角色看全部。

| 查询参数 | 类型 | 说明 |
|---|---|---|
| `level` | string | `low/medium/high/severe` 精确过滤 |
| `plot_id` | string | 地块过滤 |
| `status` | string | 预警状态过滤（`open/processing/closed/cancelled`；状态由工单集合推导，见 §5.1） |
| `limit` | int | 默认 50，范围 1–200 |

响应 `{items: RiskAlertRead[], total, limit}`；`RiskAlertRead` 字段：`id`、`detection_id`、`created_by`、`plot_id`、`crop`、`growth_stage`、`pest_name`、`risk_level`、`risk_level_label`、`risk_score`、`status`、`reasons[]`、`items[]`、`created_at`。

```bash
curl -s "http://localhost:8000/api/risk/alerts?level=severe&limit=20" \
  -H "Authorization: Bearer $TOKEN"
```

错误：`401`；`limit` 越界为 FastAPI 422（不是 400）。

### GET `/api/risk/alerts/{alert_id}`

权限：登录用户；`user` 访问他人预警 → 403。

响应 `RiskAlertDetail`：`RiskAlertRead` 全部字段 + `advice`、`role_view`、`history[]`、`temperature`、`humidity`。`role_view` 按**当前请求者角色**实时投影（同一预警不同角色看到不同深度）。

错误：`401`、`403`（无权访问该预警）、`404`（预警不存在）。

### GET `/api/risk/region-summary`

权限：`admin`/`operator`（`require_field_staff` 后再校验角色，`expert` 也会被 403）。聚合近 `days` 天的预警与工单。

| 查询参数 | 类型 | 默认 | 范围 |
|---|---|---|---|
| `days` | int | 7 | 1–90（越界 422） |

响应 `RegionSummaryResponse`：

```json
{
  "days": 7,
  "total_alerts": 12,
  "level_distribution": {"low": 1, "medium": 2, "high": 4, "severe": 5},
  "plot_ranking": [{"plot_id": "A-03", "alert_count": 5}],
  "work_order_stats": {
    "total": 6, "active_total": 5, "closed": 2, "cancelled": 1,
    "completion_rate": 0.4, "average_close_hours": 26.5,
    "effectiveness_distribution": {"improved": 1, "unchanged": 1, "worse": 0},
    "overdue_count": 1,
    "status_distribution": {"created": 1, "assigned": 1, "in_progress": 1, "closed": 2, "cancelled": 1},
    "repeated_alerts": [{"plot_id": "A-03", "pest_name": "稻飞虱", "count": 2, "window_days": 7}]
  },
  "repeated_alerts": [{"plot_id": "A-03", "pest_name": "稻飞虱", "count": 2, "window_days": 7}],
  "resource_suggestions": ["近 7 天出现 5 条严重预警，建议优先调度农技专家现场复核。"]
}
```

> 注意：`work_order_stats` 是 `compute_stats()` 的完整输出（字段同 `/work-orders/stats`）；`plot_ranking` 最多 10 个地块；`repeated_alerts` 为同地块同害虫在窗口内 ≥2 次。

错误：`401`、`403`（角色不足）、`422`（`days` 越界）。

## 4. 处置工单接口

状态机：`created → assigned → in_progress → closed`；`created/assigned/in_progress → cancelled`。创建/指派/复核/照片/关闭/取消等状态变更端点对工单行加 `FOR UPDATE` 行锁，并对关联预警加锁后重算状态，避免并发覆盖（并发关闭同一工单只有一个成功）。工单字段见 §5.2。

### POST `/api/work-orders`

权限：`admin`/`operator`/`expert`（`user` → 403）。由风险预警创建工单，可选直接指派。

请求体（`WorkOrderCreate`）：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `alert_id` | string | 是 | 预警 ID；空白 → 400，不存在 → 404；预警已 `closed/cancelled` → 400（不能新建工单） |
| `assignee_id` | int | 否 | 指派对象用户 ID；只有 `admin/expert` 能带此字段（`operator` 带会被领域层拒绝 → 403） |
| `priority` | int | 否 | 1–4；缺省按风险等级映射（severe=1、high=2、medium=3、low=4）；越界 → 400 |
| `title` | string | 否 | 缺省 `"<plot_id> <pest_name>处置工单"` |
| `description` | string | 否 | 默认空串 |

副作用：创建成功后预警 `status` 置为 `processing`。若带 `assignee_id`，工单直接进入 `assigned`，`due_at = 指派时间 + 24h`。

响应：`WorkOrderRead`（含 `alert_summary`）。

```bash
curl -s -X POST "http://localhost:8000/api/work-orders" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"alert_id":"<alert_id>","priority":1,"description":"请于 24 小时内现场复核"}'
```

错误：`400`（alert_id 空、预警已关闭/已取消、优先级越界、指派对象角色不是 operator/expert）、`403`（user 创建；operator 带 assignee_id）、`404`（预警或指派用户不存在）、`401`。

### GET `/api/work-orders`

权限：登录用户。`user` 仅自己创建的；`operator/expert` 可看全部，`mine=true` 时只看指派给自己或自己创建的；`admin` 全部。

| 查询参数 | 类型 | 说明 |
|---|---|---|
| `status` | string | 精确匹配 |
| `plot_id` | string | 地块过滤 |
| `mine` | bool | 默认 false；仅对 operator/expert 生效 |
| `limit` | int | 默认 50，1–200 |

响应 `{items: WorkOrderRead[], total, limit}`，按 `created_at desc`。

### GET `/api/work-orders/stats`

权限：`operator/expert/admin`（`user` → 403）。统计全部工单（不受 `limit` 影响）。

响应字段（`WorkOrderStatsResponse`）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `total` | int | 工单总数 |
| `active_total` | int | 非取消工单数 |
| `closed` / `cancelled` | int | 已关闭 / 已取消数 |
| `completion_rate` | float | `closed / active_total`，保留 4 位；分母 0 时为 0.0 |
| `average_close_hours` | float | 已关闭工单 `closed_at - created_at` 平均小时，保留 2 位 |
| `effectiveness_distribution` | object | 固定含 `improved/unchanged/worse` |
| `overdue_count` | int | 已关闭超 `due_at` + 未关闭但已过 `due_at` |
| `status_distribution` | object | 固定含 5 个状态键 |
| `repeated_alerts` | array | 同地块同害虫 7 天内 ≥2 次：`{plot_id,pest_name,count,window_days}` |

```bash
curl -s "http://localhost:8000/api/work-orders/stats" -H "Authorization: Bearer $TOKEN"
```

错误：`401`、`403`。

### GET `/api/work-orders/{order_id}`

权限：登录用户；`user` 访问非自己创建的工单 → 403。

响应：`WorkOrderRead` + `alert_summary`（`id/plot_id/crop/growth_stage/pest_name/risk_level/risk_score/status/created_at`；关联预警不存在时为 `null`）。

错误：`401`、`403`、`404`（工单不存在）。

### PATCH `/api/work-orders/{order_id}/assign`

权限：`admin`/`expert`。仅 `created` 状态可指派。

请求体（`WorkOrderAssign`）：`assignee_id`（int，必填语义）、`assignee_name`（string，可选但**会被忽略**，服务端始终写入目标用户的 `username`）、`assignee_role`（string，可选；若提供必须与目标用户的真实 `role` 一致，否则 400）。

校验顺序：目标用户必须存在且真实 `role` 为 `operator/expert`；`assignee_role` 与真实角色不一致 → 400；工单必须为 `created`。

副作用：`status=assigned`、`assigned_at=now`、`due_at=now+24h`。

错误：`400`（未指定处置人、工单非 created、目标用户不存在、目标角色不是 operator/expert、`assignee_role` 与真实角色不一致）、`403`（非 admin/expert）、`404`（工单不存在）。注意：**指派目标用户不存在返回 400**，不是 404。

### POST `/api/work-orders/{order_id}/review`

权限：`admin/operator/expert` 且必须是**被指派人**。仅 `assigned` 状态可提交。

请求体（`WorkOrderReview`）：`notes`（非空）、`sample_points`（int ≥1）、`observed_count`（int ≥0，默认 0）、`photos_before`（string[]，可选）。

副作用：`status=in_progress`；`review_record={notes,sample_points,observed_count,reviewed_at,reviewer_id}`；若传 `photos_before` 则覆盖写入。

错误：`400`（notes 空、采样点 <1、观测数量为负、状态不符）、`403`（非被指派人）、`404`。

### POST `/api/work-orders/{order_id}/photos`

权限：`admin/operator/expert` 且必须是**被指派人**；工单必须为 `in_progress`。

请求：`multipart/form-data`，字段名 **`files`**（可多文件，至少一个，**单次最多 5 张**）。限制：后缀 `jpg/jpeg/png/webp` 且 Content-Type 为 `image/jpeg|image/jpg|image/png|image/webp`；单张非空且 ≤5MB；文件头必须与后缀匹配（jpg/jpeg：`FF D8 FF`；png：`89 50 4E 47 0D 0A 1A 0A`；webp：`RIFF....WEBP`），否则 400「照片内容与文件格式不匹配」。

副作用：先完成全部文件的校验再统一落盘；文件写入 `backend/app/static/disposal/<order_id>/<uuid><后缀>`，URL 追加到 `photos_after`。任一步失败会回滚并删除本请求已写文件。

响应：

```json
{
  "order_id": "3f2e...",
  "urls": ["/api/static/disposal/3f2e.../a1b2c3.jpg"],
  "photos_after": ["/api/static/disposal/3f2e.../a1b2c3.jpg"],
  "items": [{"url": "/api/static/disposal/3f2e.../a1b2c3.jpg", "filename": "a1b2c3.jpg", "size": 12345}]
}
```

```bash
curl -s -X POST "http://localhost:8000/api/work-orders/<order_id>/photos" \
  -H "Authorization: Bearer $TOKEN" \
  -F "files=@after1.jpg" -F "files=@after2.png"
```

错误：`422`（未提供 `files` 字段）、`400`（空文件、单次 >5 张、格式/类型不符、文件头不匹配、>5MB、状态不是 in_progress）、`403`（非被指派人）、`404`。

### POST `/api/work-orders/{order_id}/close`

权限：**被指派人或 admin**；工单必须为 `in_progress`，且已有现场复核记录与至少 1 张处置后照片。

请求体（`WorkOrderClose`）：`close_note`（string，可空）、`effectiveness`（必填，`improved|unchanged|worse`）。

副作用：`status=closed`、`closed_at=now`、记录效果；关联预警状态由**该预警下全部工单状态重新推导**（不再是简单置 `closed`，见 §5.1）。

错误：`400`（状态不符、缺少复核记录、缺少处置后照片、效果值非法）、`403`（user，或既非被指派人也非 admin）、`404`。

### POST `/api/work-orders/{order_id}/cancel`

权限：仅 `admin`。`created/assigned/in_progress` 可取消；已关闭或已取消不能再次取消。

请求体：`{"reason": "<非空原因>"}`。副作用：`status=cancelled`、记录 `cancel_reason`；关联预警状态由该预警下全部工单状态重新推导（§5.1）。

错误：`400`（原因为空、状态不符）、`403`（非 admin）、`404`。

## 5. 核心对象

### 5.1 风险预警（`RiskAlertRead` / `RiskAlertDetail`）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string(UUID) | 预警 ID |
| `detection_id` | int/null | 关联检测记录 |
| `created_by` | int/null | 创建者用户 ID |
| `plot_id` / `crop` / `growth_stage` | string | 地块/作物/生育期 |
| `pest_name` | string | 主害虫（风险分最高） |
| `risk_level` / `risk_level_label` | string | `low/medium/high/severe` 及中文 |
| `risk_score` | int | 0–100 |
| `status` | string | 预警状态，由该预警下全部工单状态推导：无工单 `open`；任一工单 `created/assigned/in_progress` → `processing`；全部终态且存在 `closed` → `closed`；全部终态且仅 `cancelled` → `cancelled` |
| `reasons` | string[] | 可核对的中文原因 |
| `items` | object[] | 每个害虫的评估 `to_dict()` |
| `created_at` | datetime | 创建时间 |
| `advice` | object | 仅详情；完整建议卡 |
| `role_view` | object | 仅详情；按请求者角色投影 |
| `history` | object[] | 仅详情；趋势序列 |
| `temperature` / `humidity` | float/null | 仅详情 |

> 预警状态推导规则（`domain/work_order.py::derive_alert_status`）：同一预警可关联多个工单；只要还有工单处于活动状态，预警保持 `processing`；全部工单进入终态后，存在 `closed` 则为 `closed`（即使另有 `cancelled`），否则为 `cancelled`。创建/关闭/取消工单都会触发重新推导，而不是单条工单直接覆盖。

### 5.2 处置工单（`WorkOrderRead`）

`id`、`alert_id`、`plot_id`、`pest_name`、`risk_level`、`risk_level_label`、`priority`、`title`、`description`、`status`、`status_label`、`assignee_id`、`assignee_name`、`assignee_role`、`created_by`、`created_at`、`due_at`、`assigned_at`、`review_record`、`photos_before[]`、`photos_after[]`、`closed_at`、`close_note`、`effectiveness`、`cancel_reason`、`alert_summary`。

状态中文：`created=待指派`、`assigned=已指派`、`in_progress=处置中`、`closed=已关闭`、`cancelled=已取消`。

## 6. 错误码汇总

| 状态码 | 典型场景 | 响应体 |
|---|---|---|
| 200 | 新增接口成功 | 业务对象 |
| 204 | `POST /api/auth/logout` | 空 |
| 400 | 参数缺失/越界、状态机不允许、照片格式不符、评分输入非法 | `{"detail":"<中文>"}` |
| 401 | 未带/过期 token、知识库未认证 | `{"detail":"Unauthorized"}`（fastapi-users） |
| 403 | 角色不足、越权访问、非被指派人、operator 尝试指派 | `{"detail":"<中文>"}` |
| 404 | 预警/工单/检测记录/知识库条目不存在的；创建工单时指派用户不存在（指派接口为 400） | `{"detail":"<中文>"}` |
| 422 | Query/Body 类型或范围校验失败（如 `limit=500`、`days=100`） | FastAPI 标准校验错误数组 |
| 500 | 未捕获异常（如数据库不可达） | `{"detail":"Internal Server Error"}` |

> 领域错误在 API 层的映射：`WorkOrderPermissionError` → 403；`WorkOrderStateError` / `WorkOrderValidationError` → 400（`domain/work_order.py:56-88`；`work_orders.py::_raise_error` 读取 `http_status`）。API 层直接抛出的 `HTTPException`（如预警终态、照片数量/格式、目标用户不存在）按语义使用 400/403/404，具体见各端点。

## 7. curl 快速串联（闭环）

```bash
BASE=http://localhost:8000/api
# 1) 登录（用户名即邮箱）
TOKEN=$(curl -s -X POST "$BASE/auth/login" \
  -d "username=farmer@example.com&password=<password>" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
# 2) 评估并拿到 alert_id
ALERT=$(curl -s -X POST "$BASE/risk/assess" -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"plot_id":"A-03","crop":"水稻","growth_stage":"分蘖期","items":[{"pest_name":"稻飞虱","count":46,"confidence":0.92}],"history":[{"date":"2026-11-22","count":12},{"date":"2026-11-24","count":18},{"date":"2026-11-26","count":31}],"temperature":28,"humidity":85}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['alert_id'])")
# 3) 专家创建并指派工单（需要 expert/admin token：EXPERT_TOKEN；被指派人 token：OP_TOKEN）
ORDER=$(curl -s -X POST "$BASE/work-orders" -H "Authorization: Bearer $EXPERT_TOKEN" \
  -H "Content-Type: application/json" -d "{\"alert_id\":\"$ALERT\",\"assignee_id\":2}" \
  | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
# 4) 被指派人复核 → 上传照片 → 关闭
curl -s -X POST "$BASE/work-orders/$ORDER/review" -H "Authorization: Bearer $OP_TOKEN" \
  -H "Content-Type: application/json" -d '{"notes":"现场确认稻飞虱，虫量偏高","sample_points":5,"observed_count":38}'
curl -s -X POST "$BASE/work-orders/$ORDER/photos" -H "Authorization: Bearer $OP_TOKEN" -F "files=@after.jpg"
curl -s -X POST "$BASE/work-orders/$ORDER/close" -H "Authorization: Bearer $OP_TOKEN" \
  -H "Content-Type: application/json" -d '{"close_note":"已完成统防统治","effectiveness":"improved"}'
```

## 8. 验证方式

- API 集成测试：`backend/tests/api/`（B1 基线 34 passed；B4 修复后 2026-11-29 复跑 **40 passed, 2 warnings in 53.90s**，日志 `evidence/docs/logs/pytest-api.log`；t11 冻结后由 t13 复核）。使用独立 PostgreSQL schema，覆盖权限越权、非法输入、检测记录合并、工单全流程、照片校验与统计。
- 关键断言与本文件对应：`test_assess_success_for_farmer_role`（98 分/`sudden_rise`/6 部分/降级）、`test_assess_validation_errors`（400 文案）、`test_region_summary_permissions_and_payload`（403/角色）、`test_work_order_stats`（0.5 完成率）、`test_photo_upload_flow_and_validation`（400/403/落盘）、`test_photo_upload_multi_file_is_atomic`（单次 ≤5、失败清理）、`test_assign_rejects_role_spoof_and_ignores_client_name`（400/姓名忽略）、`test_close_requires_assignee_and_after_photo`（403/400/admin 可关）、`test_alert_status_only_terminal_when_all_orders_terminal`（预警状态推导）。
- 真实 LLM 调用证据：`evidence/llm/deepseek-live.json`（deepseek-chat，3498.22 ms，1016 tokens，`status=llm`）。

## 9. 已知实现差异（代码为准，如实记录）

> 原 D1「关闭工单未校验被指派人」已由 backend 在 B4 修复：现在关闭要求**被指派人或管理员**，且已有复核记录与处置后照片；下表按当前实现重新编号。

| # | 差异 | 代码事实 | 影响与处理 |
|---|---|---|---|
| D1 | 契约 §4.2 写“confidence 截断到 [0,1]”，API 层先行拒绝越界值 | `_merge_items` 对 `confidence<0 或 >1` 返回 400（`risk.py:127-132`）；domain 的 `clamp` 只在内部调用时生效 | 客户端应保证 0–1；不依赖“自动截断” |
| D2 | 契约 §5 的 assess 响应只列 `{alert_id, advice, role_view}`，实现额外返回 `assessment` | `AssessResponse.assessment`（`schemas/risk.py:38-44`） | 前端可选择使用；不影响兼容性 |
| D3 | 区域汇总权限 | `require_field_staff` 后再校验 `role in ("admin","operator")`，`expert` 返回 403（`risk.py:303-312`） | 与契约“admin/operator”一致，但 403 文案为“无权访问区域风险汇总” |
| D4 | 列表 `total` 语义 | 预警/工单列表 `total=len(items)`（`risk.py:284`、`work_orders.py:324`） | 分页总数需另取统计接口，不能把 `total` 当全量 |
| D5 | `POST /work-orders` 的 `operator` 权限 | 创建允许 operator，但若带 `assignee_id`，`domain.assign` 要求 admin/expert → 403（`work_orders.py:272-284`） | operator 只能创建待指派工单 |
| D6 | `detection_id` 类型 | Schema 声明 `Optional[str]`；实现 `int(str(detection_id))`，非数字字符串 → 404（`risk.py:180-187`）；JSON number → 422（Pydantic 不把 int 强转 str） | 客户端必须传字符串（如 `"101"`），不要传数字或 UUID |
| D7 | DeepSeek `base_url` | `.env.example` 默认 `https://api.deepseek.com/v1`，适配器实际固定 `https://api.deepseek.com`（`llm_advisor.py:16,89-117`） | 以适配器为准；`/v1` 仅为环境变量默认值，不被直接使用 |
| D8 | 关闭工单权限比契约更宽 | 契约只写“被指派人”，实现为“被指派人或 admin”（`work_orders.py:489-519`；`domain/work_order.py:258-285`） | admin 可关闭未指派给自己的工单；operator/expert 仍须为被指派人 |
| D9 | 照片上传比契约更严 | 新增单次最多 5 张与文件头（magic bytes）校验；任一步失败回滚并清理已写文件（`work_orders.py:41-47,415-486`） | 客户端应按真实图片格式上传，批量 ≤5 张 |

## 10. 源码对照表

| 端点 | 实现 | Schema / 领域 |
|---|---|---|
| GET `/knowledge/pests` | `backend/app/api/knowledge.py:47-60` | `schemas/knowledge.py:9-20,35-41`；`domain/knowledge.py:199-220` |
| GET `/knowledge/pests/{id_or_name}` | `knowledge.py:63-70` | `schemas/knowledge.py:23-32`；`domain/knowledge.py:185-197` |
| POST `/risk/assess` | `backend/app/api/risk.py:159-258` | `schemas/risk.py:10-44`；`domain/risk.py:377-577`；`domain/advice.py:218-392`；`services/llm_advisor.py:179-246` |
| GET `/risk/alerts` | `risk.py:261-284` | `schemas/risk.py:47-64,76-81` |
| GET `/risk/alerts/{alert_id}` | `risk.py:287-300` | `schemas/risk.py:66-73`；`domain/advice.py:395-466` |
| GET `/risk/region-summary` | `risk.py:303-363` | `schemas/risk.py:84-93`；`domain/work_order.py:371-429` |
| POST `/work-orders` | `backend/app/api/work_orders.py:244-293` | `schemas/work_order.py:10-18`；`domain/work_order.py:336-368` |
| GET `/work-orders` | `work_orders.py:296-324` | `schemas/work_order.py:50-87` |
| GET `/work-orders/stats` | `work_orders.py:327-334` | `schemas/work_order.py:89-101`；`domain/work_order.py:371-429` |
| GET `/work-orders/{id}` | `work_orders.py:337-347` | `schemas/work_order.py:50-79` |
| PATCH `/work-orders/{id}/assign` | `work_orders.py:350-384` | `schemas/work_order.py:20-26`；`domain/work_order.py:176-201` |
| POST `/work-orders/{id}/review` | `work_orders.py:387-412` | `schemas/work_order.py:28-34`；`domain/work_order.py:203-244` |
| POST `/work-orders/{id}/photos` | `work_orders.py:415-486` | 无独立 schema；校验见 `work_orders.py:41-47,440-452` |
| POST `/work-orders/{id}/close` | `work_orders.py:489-519` | `schemas/work_order.py:37-41`；`domain/work_order.py:258-285` |
| POST `/work-orders/{id}/cancel` | `work_orders.py:522-542` | `schemas/work_order.py:44-47`；`domain/work_order.py:287-298` |

> 文档一致性抽查（AI 初稿 vs 源码）见 [`evidence/docs/ai-consistency.md`](../evidence/docs/ai-consistency.md)；初稿原文见 [`evidence/docs/api-draft-ai.md`](../evidence/docs/api-draft-ai.md)。
