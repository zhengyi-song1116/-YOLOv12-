# 架构说明（ARCHITECTURE）

> 维护者：docs 成员；依据源码 `backend/app/**`、`frontend/src/**`（2026-11-29 核对）。
> 配套文档：[docs/API.md](API.md)（端点级细节）、[ADR-001](ADR-001-知识库存储选型.md)（知识库存储）、[ADR-002](ADR-002-风险评分模型.md)（评分模型）。

## 1. 设计目标与约束

| 目标 | 实现方式 |
|---|---|
| 风险结论可解释 | 评分完全由 `domain/risk.py` 的确定性公式给出，每个因子保留分值、原始分与贡献，原因文案带具体数字 |
| 知识库可维护、可降级 | 知识库是版本化 JSON；LLM 只补 `expert_notes`，失败不影响结构化建议 |
| 建议随角色变化 | `domain/advice.py::project_for_role` 做投影，前端只按 `visible_sections` 渲染，权限与展示同源 |
| 闭环可统计 | 工单状态机与统计是纯函数（`domain/work_order.py`），ORM 只做持久化 |
| 不新增运行时依赖 | 领域层只用标准库；API 层复用既有 FastAPI/SQLAlchemy/pydantic |
| 可测试 | `app/domain/**` 不 import fastapi/sqlalchemy/openai/redis；API 测试用 TestClient + 独立 schema |

## 2. 分层架构

```mermaid
graph TB
    subgraph FE["前端 React 18 + TypeScript + Ant Design（frontend/src）"]
        P1["/risk 风险评估页"]
        P2["/knowledge 知识库页"]
        P3["/work-orders 工单中心"]
        P4["/admin/risk 区域看板"]
        SC["services/*Service.ts（axios，Bearer JWT）"]
        CP["components/risk|knowledge|workorder"]
    end

    subgraph API["API 层 backend/app/api（FastAPI Router，前缀 /api）"]
        A1["knowledge.py"]
        A2["risk.py"]
        A3["work_orders.py"]
        AR["router.py 聚合 + main.py 挂载 /api/static"]
        RO["core/roles.py require_* 依赖注入"]
    end

    subgraph DOMAIN["领域层 backend/app/domain（纯标准库，可单测）"]
        D1["knowledge.py 知识库加载/检索/阈值"]
        D2["risk.py 确定性评分/原因"]
        D3["advice.py 6部分建议卡/5分支/角色投影"]
        D4["work_order.py 状态机/统计"]
    end

    subgraph SVC["服务层 backend/app/services"]
        L["llm_advisor.py DeepSeek 增强 + 模板降级"]
    end

    subgraph DATA["数据层"]
        M["models: RiskAlert / WorkOrder（JSONB）"]
        DB[("PostgreSQL 17.11")]
        KB[("backend/data/pest_knowledge.json 27条")]
        FS[("app/static：uploads/annotated/disposal")]
    end

    P1 --> SC
    P2 --> SC
    P3 --> SC
    P4 --> SC
    P1 --> CP
    P2 --> CP
    P3 --> CP
    SC -->|"HTTP JSON"| AR
    AR --> A1
    AR --> A2
    AR --> A3
    A1 --> RO
    A2 --> RO
    A3 --> RO
    A1 --> D1
    A2 --> D1
    A2 --> D2
    A2 --> D3
    A2 --> D4
    A2 --> L
    A3 --> D4
    A3 --> D1
    L --> D1
    A2 --> M
    A3 --> M
    M --> DB
    D1 --> KB
    A3 --> FS
```

**分层规则（代码约束）**

1. **API 层只做编排**：参数校验、权限、事务、把 ORM 行转换成领域对象并落库；不写评分/分支/状态规则。
2. **领域层不依赖框架**：`app/domain/**` 只允许标准库；所有规则可脱离数据库与网络单测（`backend/tests/domain/`，B4 后 63 项）。
3. **服务层可降级**：`LLMAdvisor.enrich` 捕获所有异常并返回模板内容；`openai` 惰性导入，无 Key 场景不加载。
4. **数据层最小化**：只新增 `risk_alerts`、`work_orders` 两张表；复杂结构（items/reasons/advice/history/review_record/photos）用 `JSONB`，避免为展示结构反复迁移。
5. **前端不复制业务规则**：只按 `advice.sections` 与 `role_view.visible_sections` 渲染；分级颜色/文案集中在 `components/risk/RiskBadge.tsx`。

## 3. 模块划分

### 3.1 后端新增模块

| 模块 | 职责 | 关键函数/类 | 依赖 |
|---|---|---|---|
| `app/domain/knowledge.py` | 知识库加载（lru_cache + 单例）、名称归一化、检索、阈值/生育期/监测配置 | `KnowledgeBase.find/list/find_by_id`、`KnowledgeEntry.threshold_for/stage_factor/monitoring`、`get_knowledge` | 标准库 |
| `app/domain/risk.py` | 五因子评分、置信度系数、四级分档、原因生成、多害虫取最高 | `assess_pest`、`assess`、`FactorBreakdown`、`RiskAssessment` | `knowledge.py` |
| `app/domain/advice.py` | 6 部分建议卡、5 类分支、优先级列表、复查计划、来源、角色投影 | `build_advice`、`resolve_branch`、`project_for_role` | `knowledge.py`、`risk.py` |
| `app/domain/work_order.py` | 工单状态机、角色/状态校验、复核记录、照片、关闭/取消、统计 | `WorkOrder.assign/submit_review/add_after_photo/close/cancel`、`compute_stats` | `risk.py`（等级映射） |
| `app/services/llm_advisor.py` | DeepSeek 调用、JSON 解析、500 字截断、Key 脱敏、模板降级 | `LLMAdvisor.enrich/template_notes/key_fingerprint` | 惰性 `openai`、`dotenv` |
| `app/models/risk_alert.py` | 预警 ORM（UUID 主键、JSONB、外键） | `RiskAlert` | SQLAlchemy |
| `app/models/work_order.py` | 工单 ORM | `WorkOrder` | SQLAlchemy |
| `app/schemas/{risk,knowledge,work_order}.py` | 请求/响应契约 | `AssessRequest/AssessResponse`、`KnowledgeEntrySummary/Detail`、`WorkOrder*` | pydantic |
| `app/api/{knowledge,risk,work_orders}.py` | 路由、权限、事务、错误映射、照片落盘 | 15 个端点 | API/domain/services |
| `app/core/roles.py` | 四角色与 `expert` 支持、`require_*` 依赖 | `effective_role`、`has_role`、`require_field_staff` | fastapi-users |

### 3.2 前端新增模块

| 模块 | 职责 |
|---|---|
| `pages/risk/RiskAssessment.tsx` | 评估表单（地块/作物/生育期/害虫/数量/置信度/历史/温湿度）、调用 `POST /risk/assess`、渲染 `AdviceCard`；支持从图像检测跳转预填 |
| `pages/knowledge/KnowledgeBase.tsx` | 列表、作物筛选、关键字搜索、详情抽屉、引用来源 |
| `pages/workorders/WorkOrders.tsx` | 统计卡片、筛选、从预警创建、详情抽屉（指派/复核/照片/关闭/取消） |
| `pages/admin/RiskDashboard.tsx` | 区域汇总、等级饼图、地块排行、重复预警、效果分布、资源建议 |
| `components/risk/AdviceCard.tsx` | 按 6 部分渲染；严格按 `role_view.visible_sections` 隐藏；展示 sources、disclaimer、分支、优先级、专家因子/趋势、操作员任务、管理员提示、LLM 状态 |
| `components/risk/{RiskBadge,RiskFactorChart}.tsx` | 等级徽标与因子图 |
| `components/workorder/{WorkOrderDrawer,ReviewForm,PhotoUploader}.tsx` | 工单交互与照片上传 |
| `components/knowledge/KnowledgeCard.tsx` | 知识库卡片 |
| `services/{riskService,knowledgeService,workOrderService}.ts` | 调用后端；对历史字段命名差异做服务层归一化，避免页面崩溃 |
| `types/{risk,knowledge,workOrder}.ts` | 类型定义 |

### 3.3 运行时与数据

```mermaid
graph LR
    Browser["浏览器 :3000（Vite dev / Nginx 生产）"] -->|"/api 代理或直连"| API["FastAPI :8000"]
    API --> PG[("PostgreSQL :5432")]
    API --> Redis[("Redis :6379")]
    API --> LLM["DeepSeek API（可选，20s 超时）"]
    API --> KBJ["pest_knowledge.json"]
    API --> ST["app/static（上传/标注/处置照片）"]
    API --> YOLO["best.pt（YOLOv12，46类）"]
```

## 4. 检测 → 预警 → 工单闭环流程

```mermaid
flowchart TD
    A["上传图片/视频"] --> B["YOLOv12 检测<br/>Detection.results"]
    B --> C{"进入风险评估？"}
    C -->|"带 detection_id"| D["聚合检测项<br/>按害虫累计数量/取最大置信度"]
    C -->|"手工录入"| E["items：pest_name/count/confidence"]
    D --> F["与手工 items 合并<br/>同名数量相加、置信度按数量加权"]
    E --> F
    F --> G["知识库匹配<br/>threshold / hazard_weight / stage_factor"]
    G --> H["风险评分<br/>density/trend/stage/env/hazard × conf_factor"]
    H --> I["四级分档 + 原因<br/>low/medium/high/severe"]
    I --> J["分支判定<br/>kb_missing > low_confidence > multi_pest > sudden_rise > standard"]
    J --> K["生成 6 部分建议卡<br/>规则引擎"]
    K --> L["DeepSeek 补充 expert_notes<br/>失败→模板降级"]
    L --> M["角色投影 role_view"]
    M --> N["持久化 RiskAlert<br/>status=open"]
    N --> O{"创建处置工单？"}
    O -->|"是（admin/operator/expert）"| P["WorkOrder status=created<br/>预警 status=processing"]
    O -->|"否"| Q["仅留档，等待复查"]
    P --> R["指派 admin/expert<br/>status=assigned, due_at=+24h"]
    R --> S["现场复核（被指派人）<br/>notes/sample_points/observed_count<br/>status=in_progress"]
    S --> T["上传处置后照片<br/>jpg/png/webp ≤5MB，单次≤5，文件头校验"]
    T --> U["关闭（被指派或 admin；需复核+照片）<br/>effectiveness→closed；预警状态按工单集合推导"]
    P -.->|"admin 取消"| V["status=cancelled<br/>预警状态按工单集合推导"]
    R -.-> V
    S -.-> V
    U --> W["统计：完成率/平均时长/效果分布/逾期/重复预警"]
    V --> W
```

**闭环的数据流要点**

- 预警与工单通过 `alert_id` 关联；工单的 `plot_id/pest_name/risk_level` 在创建时从预警快照，避免预警被修改后工单语义漂移。
- 预警状态由工单集合推导（`derive_alert_status`）：无工单 `open`；任一工单处于 `created/assigned/in_progress` → `processing`；全部终态且存在 `closed` → `closed`；全部终态且仅 `cancelled` → `cancelled`。创建/关闭/取消都会重新推导，单条工单不会直接覆盖预警状态。
- 关闭工单要求“被指派人或 admin”，且已有复核记录与至少 1 张处置后照片；`created/assigned/in_progress` 均可被 admin 取消。
- 效果统计只看 `closed` 工单；完成率分母为“非取消工单”（`active_total`）。
- 重复预警识别使用工单/预警的 `plot_id + pest_name + created_at`，窗口默认 7 天（`domain/work_order.py:451-479`；区域汇总另有同逻辑的预警计数）。

## 5. 关键时序

### 5.1 风险评估（`POST /api/risk/assess`）

```mermaid
sequenceDiagram
    autonumber
    participant U as 前端/客户端
    participant R as api/risk.py
    participant KB as domain/knowledge.py
    participant RS as domain/risk.py
    participant AD as domain/advice.py
    participant LLM as services/llm_advisor.py
    participant DB as PostgreSQL

    U->>R: POST /api/risk/assess（JWT + JSON）
    R->>R: 校验 plot_id/crop/growth_stage
    alt 提供 detection_id
        R->>DB: 读取 Detection
        DB-->>R: results[]
        R->>R: 聚合检测项并与 items 合并
    end
    R->>KB: get_knowledge() / find(pest_name)
    KB-->>R: 阈值、危害权重、生育期系数、监测配置、来源
    R->>RS: assess(items, crop, stage, history, temp, humidity)
    RS-->>R: RiskAssessment（items/level/score/reasons/trend/factor）
    R->>AD: build_advice(ctx, assessment, role)
    AD-->>R: 6 部分 advice + branch + priority_list
    R->>LLM: enrich(advice, entry)
    alt 有 Key 且调用成功
        LLM-->>R: status=llm, expert_notes
    else 无 Key / 超时 / 异常
        LLM-->>R: status=fallback_no_key|fallback_error, 模板 notes
    end
    R->>DB: INSERT risk_alerts（advice/items/reasons/history）
    R->>AD: project_for_role(advice, role)
    AD-->>R: role_view
    R-->>U: {alert_id, advice, role_view, assessment}
```

### 5.2 工单闭环（创建 → 指派 → 复核 → 照片 → 关闭）

```mermaid
sequenceDiagram
    autonumber
    participant E as expert/admin
    participant O as 被指派 operator / admin
    participant API as api/work_orders.py
    participant D as domain/work_order.py
    participant DB as PostgreSQL
    participant FS as app/static/disposal

    E->>API: POST /work-orders {alert_id, assignee_id?}
    API->>DB: 读取 RiskAlert（行锁）
    API->>API: 终态预警（closed/cancelled）拒绝建单
    API->>D: create_work_order(...)
    API->>DB: INSERT work_order（status=created/assigned）
    API->>DB: UPDATE risk_alerts.status=processing
    API-->>E: WorkOrderRead + alert_summary
    E->>API: PATCH /work-orders/{id}/assign {assignee_id}
    API->>D: WorkOrder.assign(actor=expert/admin)
    D-->>API: status=assigned, due_at=+24h
    API->>DB: UPDATE
    O->>API: POST /work-orders/{id}/review {notes, sample_points, observed_count}
    API->>API: 校验被指派人
    API->>D: submit_review(...)
    D-->>API: status=in_progress, review_record
    API->>DB: UPDATE
    O->>API: POST /work-orders/{id}/photos（multipart files，≤5 张）
    API->>API: 校验数量/大小/类型/文件头后统一落盘
    API->>FS: 写入 <order_id>/<uuid>.<ext>（失败回滚清理）
    API->>D: add_after_photo(url)
    API->>DB: UPDATE photos_after
    O->>API: POST /work-orders/{id}/close {effectiveness}
    API->>API: 校验被指派或 admin + 复核记录 + 处置后照片
    API->>D: close(...)
    API->>DB: UPDATE work_orders.status=closed
    API->>API: derive_alert_status(该预警全部工单)
    API->>DB: UPDATE risk_alerts.status
    API-->>O: WorkOrderRead
```

## 6. 数据模型

```mermaid
erDiagram
    USERS ||--o{ RISK_ALERTS : "created_by (SET NULL)"
    USERS ||--o{ WORK_ORDERS : "assignee_id / created_by (SET NULL)"
    DETECTIONS ||--o{ RISK_ALERTS : "detection_id (SET NULL)"
    RISK_ALERTS ||--o{ WORK_ORDERS : "alert_id (SET NULL)"

    RISK_ALERTS {
        string id PK "UUID 36"
        int detection_id FK
        int created_by FK
        string plot_id
        string crop
        string growth_stage
        string pest_name
        string risk_level
        int risk_score
        string status
        jsonb items
        jsonb reasons
        jsonb advice
        jsonb history
        float temperature
        float humidity
        timestamptz created_at
    }
    WORK_ORDERS {
        string id PK "UUID 36"
        string alert_id FK
        string plot_id
        string pest_name
        string risk_level
        int priority
        string title
        text description
        string status
        int assignee_id FK
        string assignee_name
        string assignee_role
        int created_by FK
        timestamptz created_at
        timestamptz due_at
        timestamptz assigned_at
        jsonb review_record
        jsonb photos_before
        jsonb photos_after
        timestamptz closed_at
        text close_note
        string effectiveness
        text cancel_reason
    }
```

- 建表：`backend/create_tables.py` 导入 `RiskAlert`、`WorkOrder` 后 `Base.metadata.create_all`（幂等），并兼容旧 `history.user_id`。
- 索引：`plot_id/status/risk_level/created_at/assignee_id/alert_id` 等常用过滤列均建索引。
- 测试隔离：每个测试会话创建独立 PostgreSQL schema，通过连接 `search_path` 指向它，结束后 `DROP SCHEMA ... CASCADE`。

## 7. 横切关注点

| 关注点 | 做法 | 位置 |
|---|---|---|
| 认证 | fastapi-users JWT（Bearer），默认 30 分钟 | `core/users.py`、`core/config.py` |
| 授权 | `require_user/require_field_staff/require_expert/require_admin` + 资源级归属校验（user 只能看自己） | `core/roles.py`、各 API |
| 错误 | 领域错误 → 中文 `HTTPException`（400/403/404）；不泄露堆栈 | `work_orders.py::_raise_error` |
| LLM 安全 | 只允许引用知识库；提示词禁止新增农药/剂量/来源；Key 脱敏 | `llm_advisor.py:21-25,179-246` |
| 上传安全 | 后缀 + Content-Type 双校验、≤5MB、工单状态校验 | `work_orders.py:41-45,363-381` |
| 降级 | LLM 失败返回模板 + 明确状态字段 | `llm_advisor.py` |
| 可观测 | `evidence/` 记录命令、退出码、耗时；日志不输出 Key | `docs/ENVIRONMENT.md`、`evidence/` |
| 文档 | 本文件、API、ADR、README、CHANGELOG 同仓库；CI 检查 | `scripts/check_docs.py`、`.github/workflows/docs.yml` |

## 8. 扩展点与已知边界

**扩展点**

- 新增害虫：向 `backend/data/pest_knowledge.json` 增加条目（至少含阈值、措施、来源），无需改代码；模型标签通过 `model_labels` 映射。
- 调整评分：修改 `domain/risk.py` 的权重/分档常量，并同步 ADR-002 与 API 文档中的示例。
- 新增分支：在 `advice.py` 增加分支常量、`resolve_branch` 优先级与文案，并补充领域测试。
- 替换存储：见 ADR-001 的“迁移触发条件”。

**已知边界（如实记录）**

1. 知识库为进程内缓存（`lru_cache` + 单例），修改 JSON 后需重启后端；无热更新接口。
2. 区域汇总按 `created_at` 时间窗统计，不做地块地理聚合；`plot_ranking` 仅按预警条数排序。
3. 前端主 chunk 约 2.1 MB（antd + recharts 单入口），未做代码分割；构建有体积告警但不失败。
4. Docker 配置沿袭原项目且未在目标环境验证（`gunicorn` 未声明）；部署以 `docs/DEPLOYMENT.md` 的本地方式为准。
5. 未做多租户/地块主数据管理，`plot_id` 为自由文本。
