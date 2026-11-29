# YoloPest 知识增强虫情监测预警及处置闭环平台

基于 YOLOv12 的害虫检测系统，在原有“图像/视频检测”之上扩展出三条链路：**虫情风险预警**、**虫情知识库与处置建议**、**检测—处置—反馈闭环**。后端 FastAPI + PostgreSQL + Redis，前端 React + TypeScript + Ant Design。

> 本 README 与 `docs/` 全部内容随源码同仓库维护；读者分析与文档取舍见 [docs/READERS.md](docs/READERS.md)，接口细节见 [docs/API.md](docs/API.md)，分层与流程见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 项目简介

系统面向农户、操作员、农技专家与管理员四类角色：

- **检测**：上传图片或视频，YOLOv12（仓库内 vendored `ultralytics`，权重 `backend/model_weights/best.pt`，46 个英文类别）输出害虫类别、置信度与标注图。
- **预警**：把检测结果（或手工录入的数量/置信度）与作物、生育期、近 7 天历史、温湿度结合，输出**低/中/高/严重**四级风险、可核对的原因与处置建议。
- **知识库**：27 条结构化害虫知识（覆盖模型 46 个标签 + 手工录入的稻飞虱），提供危害症状、高发条件、风险阈值、生育期系数、处置措施与来源。
- **闭环**：预警 → 处置工单 → 指派 → 现场复核 → 处置后照片 → 关闭 → 完成率/效果统计；同地块同害虫 7 天内重复预警会被识别。

> 检测本身不产生结论，风险结论由确定性规则引擎给出；DeepSeek 只基于检索到的知识库内容补充 `expert_notes`，未配置 Key 或调用失败时自动降级为模板说明，系统始终可运行。

## 三大创新点

### 1. 虫情风险预警：四级风险 + 可解释原因

风险分由五个因子加权得到（密度 40%、趋势 25%、生育期 15%、环境 10%、危害权重 10%），再乘以识别置信度系数：

```text
score = round(100 × (0.40×density + 0.25×trend + 0.15×stage + 0.10×env + 0.10×hazard) × conf_factor)
level = score<30 ? low : score<55 ? medium : score<85 ? high : severe
```

每条预警都带可核对的中文原因（数量/阈值倍数、近 7 天涨跌幅、连续 3 次上升、生育期系数、温湿度区间、低置信度提示），专家视图额外暴露每个因子的分值与贡献。公式与边界见 [docs/ADR-002-风险评分模型.md](docs/ADR-002-风险评分模型.md)。

### 2. 虫情知识库与处置建议：6 部分建议卡 + 5 类分支 + 角色投影

- **知识库**：`backend/data/pest_knowledge.json`（UTF-8，版本 1.0.0），按中文名/英文别名/id 检索，大小写、空格、下划线不敏感。
- **建议卡**：固定字段 + 6 个分区（风险研判、立即处置、短期措施、复查监测计划、升级条件、证据与记录）。
- **5 类分支**：`standard`、`low_confidence`、`kb_missing`、`multi_pest`、`sudden_rise`；同时满足时优先级为 `kb_missing > low_confidence > multi_pest > sudden_rise > standard`。低置信度与知识库未收录分支禁止用药建议。
- **角色投影**：`user` 只看结论/立即处置/复查/升级；`operator` 增加复核任务与照片要求；`expert` 看全部 6 部分 + 因子拆解 + 趋势 + 引用来源；`admin` 再增加区域汇总与调度提示。
- **DeepSeek 检索增强**：只把知识库条目摘要、风险原因、趋势作为上下文，要求返回 JSON `{"expert_notes": "...<=500字"}`；超时/解析失败/401 时返回模板内容并标记 `fallback_error` / `fallback_no_key`。

### 3. 检测—处置—反馈闭环

风险预警可一键创建处置工单；工单状态机为 `created → assigned → in_progress → closed`，`created/assigned/in_progress` 可 `cancelled`。指派自动设置 24 小时截止时间；现场复核必须填写采样点（≥1）与观测数量（≥0）；处置后照片（jpg/png/webp、单张 ≤5MB、单次 ≤5 张）至少 1 张、且已有复核记录才能关闭；操作人必须是被指派人或管理员；关闭时记录效果（improved/unchanged/worse）。同一预警可关联多个工单，预警状态按全部工单集合推导（`processing/closed/cancelled`）。统计输出完成率、平均关闭时长、效果分布、逾期数与重复预警。规则细节见 [docs/API.md](docs/API.md) 与 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 环境要求

以下为 **2026-11-29 在本仓库实测**的版本（详见 [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md)），不是“最低版本”猜测：

| 组件 | 实测版本 / 说明 |
|---|---|
| 操作系统 | Windows 10/11（工作区 `D:\dsstudy`），时区 Asia/Shanghai |
| Python（后端） | **3.11.17**（Anaconda 环境 `D:\anaconda\envs\yolov12\python.exe`） |
| 后端主要依赖 | FastAPI **0.115.11**、SQLAlchemy 2.0.38、asyncpg 0.30.0、fastapi-users 14.0.1、pydantic 2.10.6、openai 1.68.0、redis 5.0.1、torch 2.6.0+cpu、opencv-python-headless 4.11.0.86、uvicorn 0.34.0 |
| 数据库 | **PostgreSQL 17.11**（`yolopest/yolopest@localhost:5432/yolopest`） |
| 缓存/视频任务 | **Redis 5.0.7**（`redis://:<password>@192.168.42.26:6379/0`，本机 6379 不可用） |
| Node.js / npm | **v22.22.1** / **10.9.4**（`D:\nodejs\node.exe`） |
| 前端主要依赖 | React 18、TypeScript ~5.7.2、Vite 6.2、Ant Design 5.24、axios 1.8、recharts 2.15 |
| 前端构建工具 | `tsc -b && vite build`（terser 5.39.0，`target: esnext`，`sourcemap: false`） |
| 测试工具 | pytest 9.2.0、pytest-cov 7.1.0、pytest-asyncio 1.5.0 |
| 大模型（可选） | DeepSeek `deepseek-chat`（`https://api.deepseek.com`，OpenAI 兼容 SDK） |
| 模型权重 | `backend/model_weights/best.pt`（本地保留，9.9 MB，**不入库**） |

> 硬约束：本项目**不新增任何第三方运行时依赖**。需要更新的依赖只能走独立克隆演练，不在主工作区直接升级。

## 快速开始

### 0. 离线/受限网络说明（先读）

- 本仓库的 `frontend/node_modules`（约 199 MB）与 Python 环境已预装，**按本文命令启动不需要联网安装依赖**。
- 模型权重 `backend/model_weights/best.pt` 不在 Git 中，需本地存在。后端在导入检测服务时会实例化 `PestDetector` 并加载该权重，**缺失会导致启动失败**；请先准备权重再启动。
- DeepSeek 是**可选增强**：没有 Key、Key 失效或断网时，建议卡照常生成，`llm_status` 为 `fallback_no_key` 或 `fallback_error`。
- PostgreSQL 与 Redis 必须可达；本机 Redis 不可用时请使用 `REDIS_URL` 指向的远端实例。

### 1. 配置环境变量

```powershell
cd D:\dsstudy\yolopest
Copy-Item backend\.env.example backend\.env   # 然后填入本机真实值；禁止提交
```

根目录 `.env` 也会被后端 `config.py` 加载；两个文件都已被 `.gitignore` 忽略。

### 2. 初始化数据库表

```powershell
cd D:\dsstudy\yolopest\backend
& D:\anaconda\envs\yolov12\python.exe create_tables.py
```

`create_tables.py` 使用 `Base.metadata.create_all`，**幂等**；会创建/补齐 `users`、`detections`、`history`、`audit_logs`、`model_configs`、`risk_alerts`、`work_orders` 等表。

### 3. 启动后端

```powershell
cd D:\dsstudy\yolopest\backend
& D:\anaconda\envs\yolov12\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
```

- 健康检查：`GET http://localhost:8000/` → `{"status":"backend is running"}`
- OpenAPI 文档：`http://localhost:8000/docs`
- 静态文件：`/api/static/...`（上传图、标注图、处置照片均在 `backend/app/static/` 下）

### 4. 启动前端

```powershell
cd D:\dsstudy\yolopest\frontend
npm run dev
```

- 访问 `http://localhost:3000`（`vite.config.ts` 配置 `server.port=3000`，不是 5173）
- `/api` 已代理到 `http://localhost:8000`
- 前端请求基地址默认 `http://localhost:8000/api`（`src/services/api.ts`）；如需覆盖，在 `frontend/.env` 设置 `VITE_API_URL`

### 5. 页面入口

| 路由 | 页面 | 可见角色 |
|---|---|---|
| `/` | 首页（检测入口 + 风险/知识库/工单/看板入口卡片） | 所有登录用户 |
| `/detection`（图像检测） | 上传图片、查看检测结果，可带参跳转风险评估 | 所有登录用户 |
| `/risk` | 风险评估与建议卡 | 所有登录用户 |
| `/knowledge` | 知识库列表/搜索/详情 | 所有登录用户 |
| `/work-orders` | 工单中心（创建、指派、复核、照片、关闭、统计） | `operator` / `expert` / `admin` |
| `/admin/risk` | 区域风险看板 | `admin` |
| `/admin/users` | 用户管理（含 `expert` 角色） | `admin` |

### 6. 验证（与 CI 等价）

```powershell
# 后端测试（cwd 必须是 backend）
cd D:\dsstudy\yolopest\backend
& D:\anaconda\envs\yolov12\python.exe -m pytest tests -q
# 实测：122 passed, 1 skipped（2026-11-29 最终态复跑，t18 后 verify 42/42；B1 基线为 96 passed/1 skipped）

# 前端构建与静态检查
cd ..\frontend
npm run build     # 实测 exit 0
npm run lint      # 实测 exit 0（0 error 0 warning）
```

一键构建与只读校验：`.\scripts\build.ps1`、`.\scripts\verify.ps1`，详见 [docs/BUILD.md](docs/BUILD.md)。

## 配置说明

配置来源：`backend/.env.example`（模板，键名齐全）、根 `.env`、`backend/.env.development`。**以下只列键位与用途，不含任何真实值**；真实密钥只允许放本地未入库文件。

| 键 | 作用 | 是否敏感 | 默认/说明 |
|---|---|---|---|
| `DEBUG` | FastAPI 调试模式 | 否 | `false` |
| `SECRET_KEY` | JWT 签名密钥 | **是** | 必须替换为长随机串；不得入库 |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | 数据库账号/库名 | 口令**是** | 开发默认 `yolopest`；生产必须改 |
| `DATABASE_URL` | SQLAlchemy 异步连接串 | 含口令，**是** | `postgresql+asyncpg://<user>:<password>@<host>:5432/<db>` |
| `REDIS_URL` | Redis 连接串 | 含口令，**是** | 形如 `redis://:<password>@<host>:6379/0` |
| `DEEPSEEK_API_KEY` | DeepSeek Key（可空） | **是** | 为空则走 `fallback_no_key` 模板 |
| `DEEPSEEK_BASE_URL` | DeepSeek 地址 | 否 | 默认 `https://api.deepseek.com/v1`（适配器实际使用 `https://api.deepseek.com`） |
| `DEEPSEEK_MODEL` | 模型名 | 否 | `deepseek-chat` |
| `MODEL_PATH` | YOLO 权重路径 | 否 | `./model_weights/best.pt` |
| `IMG_SIZE` | 推理尺寸 | 否 | `640` |
| `CONF_THRESH` | 检测置信度阈值 | 否 | `0.5` |
| `CORS_ORIGINS` | 允许的前端来源，逗号分隔 | 否 | 默认含 `http://localhost:3000`、`http://127.0.0.1:3000`、`http://localhost:8000` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT 有效期（分钟） | 否 | `30` |
| `VITE_API_URL` | 前端 API 基地址 | 否 | 默认 `http://localhost:8000/api` |

> 安全约定：日志与证据不输出完整 Key；`backend/.env.example` 中只有占位符。密钥处理记录见 [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md) §6。

## 目录结构（新增部分）

```text
backend/
├── app/
│   ├── api/
│   │   ├── knowledge.py        # 知识库查询
│   │   ├── risk.py             # 风险评估/预警/区域汇总
│   │   └── work_orders.py      # 工单闭环
│   ├── domain/                 # 纯标准库领域逻辑（不依赖框架）
│   │   ├── knowledge.py        # 知识库加载/检索/阈值
│   │   ├── risk.py             # 风险评分与原因
│   │   ├── advice.py           # 6 部分建议卡 + 5 分支 + 角色投影
│   │   └── work_order.py       # 工单状态机 + 统计
│   ├── models/                 # RiskAlert / WorkOrder（JSONB）
│   ├── schemas/                # risk / knowledge / work_order
│   └── services/llm_advisor.py # DeepSeek 增强 + 模板降级
├── data/pest_knowledge.json    # 知识库 27 条
└── tests/domain|api/           # 领域单测 + API 集成测试
frontend/src/
├── pages/risk|knowledge|workorders|admin/RiskDashboard.tsx
├── components/risk|knowledge|workorder/
├── services/riskService|knowledgeService|workOrderService.ts
└── types/risk|knowledge|workOrder.ts
docs/                           # 读者/架构/API/部署/ADR/环境/构建
scripts/check_docs.py           # 文档即代码检查
```

更完整的模块职责与调用链见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 角色与权限

| 角色 | 风险建议可见深度 | 典型操作 |
|---|---|---|
| `user`（农户） | 风险结论 + 立即处置 + 复查计划 + 升级条件 | 发起评估、查看自己的预警 |
| `operator`（操作员） | 以上 + 现场复核任务/采样点/照片 + 短期措施 | 接单、复核、上传处置后照片、关闭自己被指派的工单 |
| `expert`（农技专家） | 全部 6 部分 + 因子拆解 + 历史趋势 + 知识库来源 | 评估、指派、复核、关闭自己被指派的工单 |
| `admin`（管理员） | 全部 + 区域汇总/工单完成率/重复预警/资源调度 | 区域看板、指派、关闭任意工单、取消、用户管理 |

`is_superuser=True` 视为 `admin`。权限实现见 `backend/app/core/roles.py`。

> 工单关闭最终契约：操作人必须是**被指派的 operator/expert 或 admin**，工单处于 `in_progress`，且已有现场复核记录与至少 1 张处置后照片；效果必须为 `improved/unchanged/worse`。详见 [docs/API.md](docs/API.md) §4 close。

## 常见问题

**Q1：`npm run dev` 打开 5173 打不开？**
前端端口是 **3000**（`frontend/vite.config.ts` 的 `server.port`）；后端默认 8000。

**Q2：接口 401/403？**
401 表示未登录或 token 过期（默认 30 分钟），请重新 `POST /api/auth/login`；403 表示角色不足（如 `expert` 访问 `/api/risk/region-summary`）。权限矩阵见 [docs/API.md](docs/API.md)。

**Q3：没有 DeepSeek Key 能用吗？**
能。建议卡由规则引擎生成，LLM 只补 `expert_notes`；无 Key 时返回 `llm_status=fallback_no_key` 与模板说明，不影响评估与工单。

**Q4：DeepSeek 返回 401/超时？**
历史 Key 可能已失效或网络不可达；适配器会捕获异常并返回 `fallback_error` + 模板内容，同时把脱敏后的错误写入 `advice.llm.error`。轮换 Key 后重启后端即可。

**Q5：数据库表不存在 / 缺 `risk_alerts`、`work_orders`？**
在 `backend` 目录执行 `python create_tables.py`。脚本可重复执行；测试使用独立 schema，不会污染 `public`。

**Q6：模型加载失败？**
确认 `backend/model_weights/best.pt` 存在且 `MODEL_PATH` 正确；权重不入库，需要单独获取。检测服务在应用导入时即实例化并加载模型，因此权重缺失会导致后端**启动失败**（日志会打印 `[DEBUG] 正在加载模型，路径: ...`），而不是仅检测接口不可用。

**Q7：处置照片上传 400？**
只接受 jpg/jpeg/png/webp，单张 ≤5MB、单次 ≤5 张，文件头必须与格式匹配，且工单必须处于 `in_progress`、操作人必须是被指派人；上传后文件在 `backend/app/static/disposal/<订单ID>/`，URL 形如 `/api/static/disposal/<订单ID>/<文件名>`。

**Q8：`npm run build` 报 esbuild `Access is denied`？**
这是本机 esbuild 0.25.1 对 >1MB 临时文件的已知问题；项目已用 `target:'esnext' + minify:'terser' + sourcemap:false` 规避。诊断细节见 [docs/BUILD.md](docs/BUILD.md) §6。

**Q9：测试连不上数据库？**
API 集成测试需要 PostgreSQL；默认 DSN 为 `postgresql://yolopest:yolopest@localhost:5432/yolopest`，可用 `YOLOPEST_TEST_DSN` 覆盖。测试会创建并删除独立 schema。

**Q10：Docker 一键部署可用吗？**
`docker-compose.yml` 为原项目既有配置，本次未在目标环境验证；已知 `backend/Dockerfile` 使用 `gunicorn` 但 `requirements.txt` 未声明，构建镜像后可能启动失败。本地部署请以 [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) 为准。

## 文档与变更

- 读者分析：[docs/READERS.md](docs/READERS.md)
- 架构与流程：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- API 参考：[docs/API.md](docs/API.md)
- 部署手册：[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- 设计决策：[ADR-001 知识库存储](docs/ADR-001-知识库存储选型.md)、[ADR-002 风险评分](docs/ADR-002-风险评分模型.md)
- 环境与构建：[docs/ENVIRONMENT.md](docs/ENVIRONMENT.md)、[docs/BUILD.md](docs/BUILD.md)
- 变更记录：[CHANGELOG.md](CHANGELOG.md)
- 文档重要性论证：[docs/IMPORTANCE.md](docs/IMPORTANCE.md)

## 许可证

GPL-3.0 license（沿用原项目）。
