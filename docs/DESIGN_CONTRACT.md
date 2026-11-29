# YoloPest 知识增强虫情闭环平台 — 团队实施契约（v1.0）

> 本文件是全队唯一的事实来源（single source of truth）。所有成员在开始任务前必须先读本文件；
> 任务描述与本文件冲突时，以本文件为准并向队长报告。文件将被复制到仓库 `docs/DESIGN_CONTRACT.md`。

## 0. 目标

在 `D:\studies\yolopest` 的基础上，构建“知识增强的虫情监测预警及处置闭环平台”，落地三个创新点：

1. **虫情风险预警**：综合害虫危害权重、数量与置信度、近 7 天趋势、作物与生育期、可选温湿度，输出
   `低风险/中风险/高风险/严重` 四级风险 + 可解释原因 + 建议。
2. **虫情知识库与处置建议**：结构化知识库（害虫名称、危害症状、高发条件、风险阈值、推荐处置措施、
   适用作物、注意事项），DeepSeek 只能基于检索到的知识库内容生成补充说明并显示引用来源；
   未配置 API Key 或调用失败时返回模板化建议，保证系统可运行。
3. **检测—处置—反馈闭环**：预警 → 处置工单 → 指派 → 现场复核 → 处置后照片 → 关闭 → 完成率/效果统计。

同时完成《高级软件工程》第五章综合实验报告（`D:\study\高级软工\第五章 综合实验报告.docx`）全部表格与文字要求。
实验过程（AI 辅助编程、代码理解、缺陷定位、重构、构建与依赖治理、文档工程、代码审查）必须留下可核查证据。

## 1. 环境事实（2026-11-29 实测，禁止臆造）

| 项 | 事实 |
|---|---|
| 工作区 | 仓库副本：`D:\dsstudy\yolopest`；所有写操作只能在此目录内 |
| 原项目 | `D:\studies\yolopest`（只读，最终由队长回写） |
| 系统 | Windows，工作区 D:\dsstudy |
| 后端运行环境 | `D:\anaconda\envs\yolov12\python.exe`，Python 3.11.17；已装 fastapi 0.115.11、SQLAlchemy 2.0.38、asyncpg 0.30.0、openai 1.68.0、fastapi-users 14.0.1、redis 5.0.1、torch 2.6.0+cpu、opencv 4.11.0、httpx 0.28.1、pydantic、greenlet、python-multipart、python-dotenv |
| pytest | `D:\anaconda\envs\yolov12` 已安装 pytest 9.2.0、pytest-cov、pytest-asyncio（2026-11-29 实测安装成功）。直接 `& "D:\anaconda\envs\yolov12\python.exe" -m pytest ...`，覆盖率用 pytest-cov，无需自写 tracer |
| 文档/报告环境 | `C:\Users\songyinghao\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（Python 3.12.14，含 python-docx 1.2.0） |
| 前端 | Node v22.22.1（`D:\nodejs\node.exe`）、npm 10.9.4；`frontend/node_modules` 已存在（199 MB），日常验证直接 `npm run build` / `npm run lint`；不得随意重装或升级依赖（依赖升级演练在独立克隆中进行）。`npm audit` 用官方 registry 可得到真实漏洞数据 |
| 数据库 | PostgreSQL 17.11 服务运行中；`yolopest/yolopest@localhost:5432/yolopest` 可连接；用户 `yolopest` **不能建库**，但可建 schema；不允许破坏 public 下已有 2 个用户数据 |
| 测试数据库 | 每个测试会话在 `yolopest` 库中创建独立 schema（如 `test_<随机后缀>`），通过连接 `search_path` 指向它；结束后 `DROP SCHEMA ... CASCADE` |
| Redis | `redis://:123456@192.168.42.26:6379/0` **实测可连接**（Redis 5.0.7，ping 成功）；视频处理可做端到端验证（本机 OpenCV 可写 WebM/MP4 测试视频）。本机 localhost:6379 不可用 |
| 外网 | 可联网：pypi.org 与 registry.npmjs.org 均返回 200，`pip download/install` 与 `npm view` 实测可用；前端 `.npmrc` 指向 `registry.npmmirror.com`（其不支持 audit），`npm audit` 必须加 `--registry=https://registry.npmjs.org`。禁止擅自升级运行时依赖；依赖升级演练只在独立克隆中进行 |
| DeepSeek | `https://api.deepseek.com` 可达；`.env` 中 `DEEPSEEK_API_KEY` 实测有效（`deepseek-chat` 0.6s 返回“收到”）。LLM 适配器必须真实调用并留下 live 证据；单元测试默认 mock，另设 opt-in live 测试（`YOLOPEST_LIVE_LLM=1`）。禁止在日志/证据中输出 Key |
| 模型 | `backend/model_weights/best.pt` 可加载，46 个英文类别；`ultralytics` 通过 `PYTHONPATH=backend` 使用仓库内 vendored 版本 |
| 时区 | Asia/Shanghai |

**硬约束**：不得新增任何第三方运行时依赖（无法联网安装）；新代码只能依赖 Python 标准库、项目已有依赖、前端已有依赖。
不得修改 `.env` 中的真实密钥；不得把密钥写入代码、文档或证据。

## 2. 目录与文件所有权（防止并发冲突）

| 成员 | 独占写入范围 |
|---|---|
| backend | `backend/app/domain/**`、`backend/app/services/llm_advisor.py`、`backend/app/services/video.py`、`backend/app/services/video_pipeline.py`、`backend/app/models/risk_alert.py`、`backend/app/models/work_order.py`、`backend/app/schemas/risk.py`、`work_order.py`、`knowledge.py`、`backend/app/api/risk.py`、`knowledge.py`、`work_orders.py`、`backend/app/core/roles.py`、`backend/app/schemas/admin.py`、`backend/app/api/router.py`、`backend/create_tables.py`、`backend/data/**`、`backend/tests/**`、`backend/scripts/**`、`backend/requirements-dev.txt`(仅追加 dev 依赖声明) |
| frontend | `frontend/src/**`（新增 risk/knowledge/workorder 页面、组件、服务、类型；修改 `App.tsx`、`AppLayout.tsx`、`Home.tsx`、`ImageDetection.tsx`、`pages/admin/UserManagement.tsx`） |
| build | 根目录 `scripts/build.ps1`、`scripts/verify.ps1`、`VERSION`、`.github/**`、`.gitignore`、`backend/requirements-dev.txt`(初始创建)、`docs/BUILD.md`、`docs/ENVIRONMENT.md`、`evidence/build/**`、`evidence/deps/**`、`_dependabot_pr/**` |
| docs | `README.md`、`docs/**`（除 BUILD.md/ENVIRONMENT.md）、`CHANGELOG.md`、`scripts/check_docs.py`（与 build 的脚本不同文件）、`evidence/docs/**` |
| qa | `evidence/analysis/**`、`evidence/debug/**`、`evidence/review/**`、`evidence/acceptance/**`、`backend/tests/test_defects.py`（T8 创建；T9 后由 backend 修复时可改） |
| report | `report/**`（含最终 docx 与数据清单），不改仓库源码 |

其他文件如需修改，先向队长报告。**禁止**执行 `git commit / checkout / branch / merge / reset`（M1 引导阶段与 _dependabot_pr 克隆除外，见任务描述）。

## 3. 角色模型

现有 `user/operator/admin`，新增 `expert`（农技专家）。`User.role` 取值：`user | operator | expert | admin`；`is_superuser=True` 视为 admin。

| 角色 | 风险建议可见深度 |
|---|---|
| user（农户） | 风险结论 + 立即处置 + 复查计划 + 升级条件（不需完整因子与知识库全文） |
| operator（操作员） | 以上 + 现场复核任务、采样点、照片上传、工单处理 |
| expert（农技专家） | 全部 6 部分 + 因子拆解 + 历史趋势 + 知识库来源 |
| admin（管理员） | 全部 + 区域风险汇总、工单完成率、重复预警、资源调度 |

## 4. 领域设计（backend 必须严格实现，测试与前端按此联调）

### 4.1 知识库

文件 `backend/data/pest_knowledge.json`，UTF-8，结构：

```json
{
  "version": "1.0.0",
  "updated_at": "2026-11-29",
  "pests": [
    {
      "id": "rice_planthopper",
      "name": "稻飞虱",
      "display_name": "稻飞虱",
      "aliases": ["褐飞虱", "rice planthopper", "brown planthopper"],
      "crops": ["水稻"],
      "hazard_weight": 1.3,
      "symptoms": "……",
      "high_incidence": {
        "description": "……",
        "temp": [22, 30],
        "humidity": [80, 95],
        "season": "……"
      },
      "risk_thresholds": {"default": 22, "水稻": 22},
      "stage_risk": {"苗期": 1.0, "分蘖期": 1.2, "拔节期": 1.1, "抽穗期": 1.0, "灌浆期": 0.9, "成熟期": 0.7},
      "measures": {
        "immediate": ["……"],
        "short_term": ["……"],
        "escalation": ["……"],
        "monitoring": {"recheck_after_hours": 24, "sample_points": 5, "upgrade_if_count_above": 80}
      },
      "cautions": ["……"],
      "sources": [{"type": "knowledge_base", "title": "害虫知识库：稻飞虱-水稻分蘖期风险规则"}]
    }
  ]
}
```

- 官方模型 46 类英文标签必须能映射：至少为 `rice leaf roller`(稻纵卷叶螟)、`rice gall midge`(稻瘿蚊)、`rice water weevil`(稻水象甲)、`red spider`(红蜘蛛)、`corn borer`(玉米螟)、`aphids`(蚜虫)、`black cutworm`(小地老虎)、`grub`(蛴螬)、`mole cricket`(蝼蛄)、`wireworm`(金针虫)、`Thrips`(蓟马)、`Prodenia litura`(斜纹夜蛾) 建条目；另外必须有 `稻飞虱`（用户示例，模型虽不直接输出但需支持手工录入）。
- 每条中文名 + 英文别名都要能被 `KnowledgeBase.find()` 命中（大小写、空格、下划线不敏感）。
- 每条的 `measures.immediate/short_term/escalation` 至少各 2 条，`sources` 至少 1 条，`cautions` 至少 1 条。内容必须专业、可执行、合规（优先物理/生物/农业防治，化学防治提示遵循当地植保部门与农药标签）。

### 4.2 风险评分（确定性、可解释）

输入：单害虫 `count`, `confidence`, `pest_name`；作物、生育期、近 7 天历史（日期+数量，升序）、可选温度/湿度。

```
threshold      = entry.risk_thresholds[crop] 或 ["default"]
density_ratio  = count / max(threshold, 1)
density_score  = clamp(density_ratio / 2.0, 0, 1)          # 2 倍阈值=满分
trend_rate     = (last - first) / max(first, 1)             # 至少 2 个点；否则 0
trend_score    = clamp(trend_rate / 1.0, 0, 1)              # +100% = 满分
stage_factor   = entry.stage_risk.get(growth_stage, 1.0)
stage_score    = clamp((stage_factor - 0.6) / 0.6, 0, 1)
env_score      = 温湿度与高发区间匹配度：都在区间=1，一个在=0.5，都不在=0；未提供=0.5
hazard_score   = clamp((hazard_weight - 0.5) / 1.0, 0, 1)
raw_score      = 100 * (0.40*density + 0.25*trend + 0.15*stage + 0.10*env + 0.10*hazard)
conf_factor    = 1.0 (conf>=0.7) / 0.9 (0.5<=conf<0.7) / 0.75 (conf<0.5)
score          = round(raw_score * conf_factor)
level          = score < 30 ? low : score < 55 ? medium : score < 85 ? high : severe
```

- 知识库未收录：threshold 视为 1，`hazard_weight` 0.8，`kb_matched=false`，并进入 `kb_missing` 分支。
- 数量为 0 视为无风险（low，score=0，原因说明未检出）。
- 多害虫：逐项评分后按 score 降序，整体 `level/score` 取最高项。
- 原因（`risk_reasons`）必须包含可核对的数字，至少覆盖：
  - 数量与阈值倍数（如“检测数量为 46，超过知识库阈值 2.1 倍”）；
  - 近 7 天趋势（有历史时，如“近 7 天数量增长 68%”；3 次连续上升时给出“近 3 次检测数量分别为 12、18、31，呈持续上升趋势”）；
  - 生育期（stage_factor>=1.1 时“当前处于分蘖期，属于高风险生育阶段”）；
  - 温湿度（提供且在区间内时）。
- `FactorBreakdown` 暴露每个因子分值、原始分、置信度系数，供专家角色展示。
- 边界：`confidence` 截断到 [0,1]；`count<0` 抛 `ValueError`；历史日期乱序先按日期排序；`threshold<=0` 按 1 处理。

### 4.3 处置建议卡（6 部分 + 用户给定 JSON 字段）

函数 `build_advice(ctx, assessment, kb, role="expert", work_order_id=None) -> dict`，返回同时包含：

用户给定字段（命名不得改）：
`detection_id, pest_name, crop, growth_stage, risk_level, risk_score, risk_reasons, immediate_actions, short_term_actions, monitoring_plan{recheck_after_hours,sample_points,upgrade_if_count_above}, escalation, sources, disclaimer`

新增字段：
- `sections`: 6 个键 `risk_judgment, immediate_actions, short_term_actions, monitoring_plan, escalation, evidence_and_records`，每个值为 `{title, items[], summary}` 或对象。
- `branch`: `standard | low_confidence | kb_missing | multi_pest | sudden_rise`（多分支同时满足时优先级：`kb_missing > low_confidence > multi_pest > sudden_rise > standard`）。
- `priority_list`: 多害虫时的 `[{priority, pest_name, risk_level, risk_score}]`。
- `factor_breakdown`: 主害虫因子明细。
- `trend_series`: `[{date,count}]`。
- `work_order_id`、`disclaimer`（固定：“具体防治措施应遵循当地植保部门和农药标签要求。”）。

**分支规则（必须实现并测试）**：

1. `standard`：高置信度（>=0.5）且知识库命中且单害虫：输出完整 6 部分。
2. `low_confidence`（主害虫 conf<0.5）：立即处置第一条必须是“先由农技人员确认害虫种类”；**禁止出现用药建议**；`short_term_actions` 只能物理监测/隔离/采样；`immediate_actions` 明确“当前识别置信度较低……”。
3. `kb_missing`：`immediate_actions` 第一条“采集样本送检并上传清晰图片”；`sources` 至少一条“知识库未收录该害虫”；**禁止用药建议**。
4. `multi_pest`：`priority_list` 按风险从高到低；`risk_judgment` 第一项列出“优先级 1：稻飞虱，高风险”；建议以主害虫为主，其余给出复查要求。
5. `sudden_rise`（trend_rate>=0.5 或连续 3 次上升）：`risk_judgment` 与 `immediate_actions` 必须显式写出“近 3 次检测数量分别为 …，呈持续上升趋势”。

`monitoring_plan` 来自知识库 `measures.monitoring`，并叠加地块/作物；`recheck_after_hours` 按风险等级调整：低 72、中 48、高 24、严重 12。
`evidence_and_records` 必须含：`sources`（知识库+历史记录来源）、`work_order_id`（可为空）、`photos_before`、`photos_after`、`feedback`（可为空）。

### 4.4 角色投影

`project_for_role(advice, role) -> dict`：

```json
{"role": "farmer", "detail_level": "brief", "sections": {...}, "visible_sections": ["risk_judgment","immediate_actions","monitoring_plan","escalation"]}
```

- `farmer`：仅 `risk_judgment`（只保留 pest_name/risk_level/risk_score）、`immediate_actions`、`monitoring_plan`、`escalation`。
- `operator`：`risk_judgment`（含数量/置信度/等级/原因）、`immediate_actions`、`short_term_actions`、`monitoring_plan`、`evidence_and_records`；附 `field_tasks`（复核地块、采样点数、照片要求）。
- `expert`：全部 6 部分 + `factor_breakdown` + `trend_series` + `sources`。
- `admin`：expert 全部内容 + `admin_notes`（区域汇总入口、重复预警提示、资源调度提示）。真实区域汇总由 `/api/risk/region-summary` 提供。

### 4.5 DeepSeek 适配器（`llm_advisor.py`）

```python
class LLMAdvisor:
    def __init__(self, client=None, api_key=None, model="deepseek-chat", timeout=8.0): ...
    def enrich(self, advice: dict, entry: KnowledgeEntry | None) -> dict:
        # {"status": "llm" | "fallback_no_key" | "fallback_error",
        #  "expert_notes": str, "provider": "deepseek" | "template", "error": str | None}
```

- 未配置 Key：直接返回 `fallback_no_key`，`expert_notes` 用模板（基于知识库字段拼接），不得抛异常。
- 配置 Key：`openai` 在方法内惰性导入，`base_url=https://api.deepseek.com`，`model=deepseek-chat`，`temperature=0.2`，`timeout=20s`，`max_tokens=600`；prompt 必须包含知识库条目全文摘要 + 风险原因 + 趋势，并明确“只能引用给定知识库内容，不得新增农药名称或剂量，不得编造来源”。
- 期望 LLM 返回 JSON `{"expert_notes": "<=500字"}`；解析失败/超时/异常 → `fallback_error` + 模板内容。
- 结构化 6 部分永远由规则引擎生成，LLM 只补充 `expert_notes`；`sources` 永远来自知识库与历史记录。
- 单元测试默认用 Fake client，不产生网络调用；另提供 `backend/scripts/llm_live_smoke.py` 真实调用（读 `.env`，输出 `evidence/llm/deepseek-live.json`，脱敏 Key）。live 测试用 `@pytest.mark.live`，仅当 `YOLOPEST_LIVE_LLM=1` 时运行。

### 4.6 工单状态机（纯函数 + ORM）

状态：`created → assigned → in_progress → closed`；`created/assigned/in_progress → cancelled`。
字段：`id, alert_id, plot_id, pest_name, risk_level, priority(1-4), title, description, status, assignee_id, assignee_name, assignee_role, created_by, created_at, due_at, assigned_at, review_record, photos_before, photos_after, closed_at, close_note, effectiveness, cancel_reason`。

规则：
- `assign`：仅 admin/expert 可指派；目标角色 operator/expert；状态必须 `created`；`due_at = now + 24h`。
- `submit_review`：仅被指派人；状态 `assigned`；必填 `notes, sample_points>=1, observed_count>=0`，可带 `photos_before`。
- `add_after_photo`：仅被指派人；状态 `in_progress`；照片 URL 非空。
- `close`：仅被指派人在 `in_progress` 状态，且 `review_record` 非空、`photos_after` 至少 1 张；`effectiveness ∈ improved/unchanged/worse`。
- `cancel`：仅 admin；`reason` 非空。
- 统计 `compute_stats(orders)`：完成率 = closed/(非 cancelled 总数)，平均关闭时长（小时），效果分布，逾期数，重复预警地块（同地块+同害虫 7 天内 >=2 次）。

`WorkOrderError(ValueError)` 携带中文消息；API 层映射为 400/403/404。

## 5. API 契约

统一前缀 `/api`；认证沿用 Bearer JWT；错误用 `HTTPException(status_code, detail=<中文>)`。
新增/修改端点：

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/knowledge/pests?crop=&q=` | 登录 | 知识库列表（含 display_name、阈值摘要） |
| GET | `/knowledge/pests/{id_or_name}` | 登录 | 单条详情；未收录 404 |
| POST | `/risk/assess` | user+ | 风险评估并持久化预警，返回 `{alert_id, advice, role_view}` |
| GET | `/risk/alerts?level=&plot_id=&status=&limit=` | 登录 | user 只能看自己创建的；operator/expert/admin 看全部 |
| GET | `/risk/alerts/{alert_id}` | 登录 | 详情 + `role_view`；越权 403 |
| GET | `/risk/region-summary?days=7` | admin/operator | 区域风险汇总、工单完成率、重复预警、资源调度建议 |
| POST | `/work-orders` | admin/expert/operator | 由预警创建工单 `{alert_id, assignee_id?, priority?}` |
| GET | `/work-orders?status=&plot_id=&mine=` | 登录 | user 只看自己创建的；operator/expert 看指派给自己或全部（`mine=true` 过滤） |
| GET | `/work-orders/{id}` | 登录 | 详情（含预警摘要、照片） |
| PATCH | `/work-orders/{id}/assign` | admin/expert | `{assignee_id}` |
| POST | `/work-orders/{id}/review` | 被指派 operator/expert | 现场复核记录 |
| POST | `/work-orders/{id}/photos` | 被指派 operator/expert | multipart 上传处置后照片（jpg/png/webp，<=5MB），保存 `app/static/disposal/{order_id}/`，返回 URL 列表 |
| POST | `/work-orders/{id}/close` | 被指派 operator/expert/admin | `{close_note, effectiveness}` |
| POST | `/work-orders/{id}/cancel` | admin | `{reason}` |
| GET | `/work-orders/stats` | operator/expert/admin | 完成率、平均时长、效果分布、逾期、重复预警 |

`POST /risk/assess` 请求体：

```json
{
  "detection_id": "可选，字符串；提供时从 Detection.results 读取检测项并与 items 合并",
  "plot_id": "A-03",
  "crop": "水稻",
  "growth_stage": "分蘖期",
  "items": [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
  "history": [{"date": "2026-11-22", "count": 12}, {"date": "2026-11-24", "count": 18}, {"date": "2026-11-26", "count": 31}],
  "temperature": 28.0,
  "humidity": 85.0
}
```

响应 `advice` 必须与 4.3 完全一致；`role_view` 按当前角色返回。`detection_id` 不存在 404；`items` 为空 400；
`count<0` 400；`crop/growth_stage/plot_id` 为空 400；`history` 未来日期忽略。
`GET /risk/alerts` 与工单列表按 `created_at desc`，默认 limit 50，最大 200。

**DB 模型**：`RiskAlert`、`WorkOrder` 使用 `JSONB`；`id` 为 UUID 字符串；外键指向 `users.id` / `risk_alerts.id`（`ondelete` 合理）。
`backend/create_tables.py` 必须导入并创建新表（幂等）。

## 6. 前端契约

- 路由：`/risk`（风险评估与建议）、`/knowledge`（知识库）、`/work-orders`（工单中心）、`/admin/risk`（区域看板）。
- 菜单：`AppLayout` 根据 `user.role` 显示：所有登录用户可见风险/知识库；operator/expert 可见工单中心；admin 可见 `/admin/risk` 与工单中心。
- 服务：`services/riskService.ts`、`knowledgeService.ts`、`workOrderService.ts`；类型 `types/risk.ts`、`knowledge.ts`、`workOrder.ts`。
- 组件（新增）：`components/risk/RiskBadge.tsx`、`AdviceCard.tsx`、`RiskFactorChart.tsx`；`components/workorder/WorkOrderDrawer.tsx`、`ReviewForm.tsx`、`PhotoUploader.tsx`；`components/knowledge/KnowledgeCard.tsx`。
- 页面必须处理 loading / 空态 / 接口错误（中文提示），assess 表单校验：必填地块、作物、生育期、害虫、数量、置信度（0-1）。
- `AdviceCard` 按 6 部分分区展示；根据 `role_view.visible_sections` 隐藏不可见部分；显示 `sources` 引用与 `disclaimer`。
- 工单页支持：列表筛选、创建（从预警）、指派、现场复核表单、照片上传、关闭（效果选择）、统计卡片。
- 不得新增 npm 依赖；必须 `npm run build` 与 `npm run lint` 通过。
- 全部中文文案；风格与现有 antd 页面一致。

## 7. 测试与度量

- 单元测试：`backend/tests/domain/`，不得 import fastapi/sqlalchemy/openai/redis；覆盖知识库、风险评分、5 个分支、角色投影、LLM 降级、工单状态机与统计。
- API 集成测试：`backend/tests/api/`，用 `fastapi.testclient.TestClient` + 独立 schema；覆盖 assess、知识库、工单全流程、权限越权、非法输入。
- **覆盖率**：`python -m pytest tests --cov=app --cov-report=term-missing --cov-report=json:evidence/test/coverage.json`（pytest-cov，真实覆盖率）；新增逻辑覆盖率目标 >=70%。如 pytest-cov 不可用才回退自写 tracer。
- 前端：`npm run build`、`npm run lint`；不引入测试框架。
- 每个任务结束必须把命令、退出码、关键输出记录到 `evidence/` 对应目录（见任务描述）；报告数据只能引用这些实测记录。

## 8. 证据与报告数据

- `evidence/build/`：构建日志、耗时、产物路径与大小、两次构建校验值。
- `evidence/test/`：pytest 输出、覆盖率、缺陷回归测试前后结果。
- `evidence/deps/`：依赖树、漏洞扫描（附 URL）、自动升级 PR 记录。
- `evidence/docs/`：AI 生成文档的逐项一致性核对表。
- `evidence/analysis/`：调用链 Mermaid 图、AI 解释偏差 >=2。
- `evidence/debug/`：D1-D3 最小复现、AI 假设、验证过程、修复与回归测试。
- `evidence/review/`：PR 描述、diff stat、人工/静态/AI 审查意见、重合度。
- `evidence/acceptance/`：最终验收清单与关键数据汇总（供报告直接引用）。
- `report/`：报告数据清单与最终 docx。

证据文件使用 Markdown/文本，必须包含命令、时间、退出码/结果；禁止编造数据，无法测量的指标写明原因与替代证据。

## 9. 质量红线

1. 不得新增运行时第三方依赖；测试/分析工具（pytest、pytest-cov、pytest-asyncio、pip-audit 等）可安装。不得联网安装运行时依赖。
2. 不得把真实 API Key、密码、token 写入仓库/证据。
3. 既有对外接口行为不得破坏；不得修改 `backend/ultralytics/**`。
4. Python 3.11 语法兼容；类型注解完整；公开函数写中文 docstring。
5. 错误信息中文；日志不得输出密钥。
6. 前端不得出现 `any` 泛滥（新代码尽量显式类型）；不得用 `@ts-ignore`。
7. 任何成员不得越界写他人文件；不得执行 git 写操作（除任务明确授权）。
8. 任务完成后必须报告：变更文件、执行的命令与结果、证据路径、遗留问题。

## 10. 与报告章节的对应

| 报告要求 | 产出 |
|---|---|
| 任务一 1.1 代码实现 | B1 实现 + T2/T9/T11 提示词迭代 + 覆盖率 + 人工修正记录 |
| 任务一 1.2 代码理解 | QA 调用链分析 + AI 偏差 |
| 任务一 1.3 代码调试 | 重构引入的 D1-D3 + 定位/修复/回归 |
| 任务一 1.4 可维护性 | `_process_video` 重构前后度量 |
| 任务二 | 构建脚本、两次构建、构建系统比较、依赖树、漏洞、Dependabot |
| 任务三 | README/API/ADR/CHANGELOG、docs-as-code、AI 文档一致性 |
| 任务四 | PR 评审、R1-R5、人工/静态/AI 对比 |
| 六~九 | report 成员据 evidence 填写 |
