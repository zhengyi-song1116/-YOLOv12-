# 部署手册（DEPLOYMENT）

> 维护者：docs 成员。适用版本 `VERSION=1.0.0`；实测环境见 [docs/ENVIRONMENT.md](ENVIRONMENT.md)（2026-11-29）。
> 本手册以**本地进程部署**为主路径；Docker 路线为原项目既有配置，未在目标环境验证，风险见 §6。
> 所有命令中的路径均为本仓库实测路径；密钥只写占位符，禁止把真实值写入仓库或证据。

## 1. 部署拓扑与前置条件

```text
浏览器 ──> 前端（Vite dev :3000 / Nginx :80）
              │  /api 代理或 VITE_API_URL
              ▼
         FastAPI（uvicorn :8000）
              ├── PostgreSQL 17.11（业务数据：users/detections/risk_alerts/work_orders…）
              ├── Redis 5.0.7（缓存/视频任务；本机 6379 不可用，用 REDIS_URL 指定）
              ├── DeepSeek API（可选；不可用时自动模板降级）
              ├── backend/model_weights/best.pt（YOLOv12，46 类；不入库）
              └── backend/app/static/（uploads/annotated/disposal，需可写）
```

| 前置条件 | 要求 | 核验命令 |
|---|---|---|
| Python | 3.11.17（Anaconda `D:\anaconda\envs\yolov12\python.exe`） | `& D:\anaconda\envs\yolov12\python.exe --version` |
| Node.js / npm | v22.22.1 / 10.9.4 | `node --version`；`npm --version` |
| PostgreSQL | 17.11，库 `yolopest` 可连接；账号可建 schema（不可建库） | `psql "postgresql://yolopest:***@localhost:5432/yolopest" -c "select version();"` |
| Redis | 可达（`REDIS_URL`）；本机 6379 不可用时指向远端 | `redis-cli -u "$REDIS_URL" ping` → `PONG` |
| 模型权重 | `backend/model_weights/best.pt` 存在（约 9.9 MB，不入库） | `Test-Path backend\model_weights\best.pt` |
| 端口 | 8000（后端）、3000（前端 dev） | `Get-NetTCPConnection -LocalPort 8000,3000` |

## 2. 本地部署（推荐路径）

### 2.1 配置环境变量

```powershell
cd D:\dsstudy\yolopest
Copy-Item backend\.env.example backend\.env
notepad backend\.env    # 填入数据库口令、SECRET_KEY、可选的 DEEPSEEK_API_KEY
```

后端 `app/core/config.py` 会加载 `backend/.env`；`llm_advisor.py` 额外尝试 `backend/.env`、仓库根 `.env`、`backend/.env.development`（`override=False`，先加载者优先）。**这两个文件均被 `.gitignore` 忽略，禁止提交。**

### 2.2 初始化数据库

```powershell
cd D:\dsstudy\yolopest\backend
& D:\anaconda\envs\yolov12\python.exe create_tables.py
```

预期日志：`所有数据库表已成功创建！` 并打印 `public` 下表现状。脚本使用 `create_all`，可重复执行；不会删除已有数据（`public.users` 的既有 2 行保持不变）。

新增表：

| 表 | 用途 | 关键列 |
|---|---|---|
| `risk_alerts` | 风险预警 | `id`(UUID)、`detection_id`、`created_by`、`plot_id`、`risk_level`、`risk_score`、`status`、`items/reasons/advice/history`(JSONB)、`created_at` |
| `work_orders` | 处置工单 | `id`(UUID)、`alert_id`、`assignee_id`、`status`、`priority`、`due_at`、`review_record`(JSONB)、`photos_before/photos_after`(JSONB)、`effectiveness` |

### 2.3 启动后端

```powershell
cd D:\dsstudy\yolopest\backend
& D:\anaconda\envs\yolov12\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
```

验证：

```powershell
Invoke-RestMethod http://localhost:8000/            # {"status":"backend is running"}
Invoke-WebRequest http://localhost:8000/docs        # 200，OpenAPI 页面
```

> 启动时 `main.py` 导入检测路由会实例化 `PestDetector` 并加载 `best.pt`（CPU 环境较慢）；**权重缺失会导致启动失败**，请先准备 `backend/model_weights/best.pt`。风险/知识库/工单接口与检测共用同一进程，不能脱离该导入单独启动。

### 2.4 启动前端

```powershell
cd D:\dsstudy\yolopest\frontend
npm run dev
```

- 访问 `http://localhost:3000`；`/api` 由 Vite 代理到 `http://localhost:8000`（`vite.config.ts`）。
- 生产构建：`npm run build` → `frontend/dist/`（已被 `.gitignore` 忽略），用 Nginx 托管并反代 `/api`。
- 如前后端分离部署，在 `frontend/.env` 设置 `VITE_API_URL=http://<backend-host>:8000/api` 后重新构建。

### 2.5 初始账号与角色

- 注册接口 `POST /api/auth/register` 创建的用户固定 `role=user`。
- 管理员可在用户管理页改角色，对应接口 `PATCH /api/admin/users/{user_id}/role`，`role` 取值 `user|operator|expert|admin`（`role=admin` 同时置 `is_superuser=true`）；`is_superuser=true` 一律视为 `admin`。
- 生产环境请先创建/提升至少 1 个管理员；公开注册当前没有开关，属已知限制（见 §6 L4）。

## 3. 环境变量

键位来自 `backend/.env.example` 与 `app/core/config.py`；**不在此文档写任何真实值**。

| 键 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `DEBUG` | 否 | `false` | 调试模式 |
| `SECRET_KEY` | **是（生产）** | 占位默认值 | JWT 签名密钥，必须替换为长随机串 |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | 是 | `yolopest` | 数据库账号/口令/库名 |
| `DATABASE_URL` | 是 | 由上面三项拼接 | `postgresql+asyncpg://<user>:<password>@<host>:5432/<db>` |
| `REDIS_URL` | 是 | `redis://localhost:6379/0` | 视频/缓存使用；本机不可用时指向远端 |
| `DEEPSEEK_API_KEY` | 否 | 空 | 为空 → `fallback_no_key`；失效/超时 → `fallback_error` |
| `DEEPSEEK_BASE_URL` | 否 | `https://api.deepseek.com/v1` | 环境变量默认值；适配器实际使用 `https://api.deepseek.com`（见 API §9 D7） |
| `DEEPSEEK_MODEL` | 否 | `deepseek-chat` | 模型名 |
| `MODEL_PATH` | 否 | `./model_weights/best.pt` | YOLO 权重（相对 `backend/` 工作目录） |
| `IMG_SIZE` | 否 | `640` | 推理尺寸 |
| `CONF_THRESH` | 否 | `0.5` | 检测置信度阈值 |
| `CORS_ORIGINS` | 否 | 含 localhost:3000/8000 | 逗号分隔的允许来源；生产必须改成实际域名 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 否 | `30` | JWT 有效期 |
| `VITE_API_URL` | 否 | `http://localhost:8000/api` | 前端构建期变量，放 `frontend/.env` |

安全要求：

1. 真实 Key/口令只放本地 `.env`、`backend/.env.development`，二者已忽略；
2. 日志/证据不输出完整 Key（适配器提供 `key_fingerprint()` 只输出长度与前缀）；
3. 轮换 Key 后重启后端；历史 `backend/.env.development` 中的 Key 已失效（401），请更新或删除；
4. `CORS_ORIGINS` 不要使用 `*`（当前配置为显式列表）。

## 4. 健康检查与日常运维

| 检查项 | 方法 | 期望 |
|---|---|---|
| 进程存活 | `GET /` | `{"status":"backend is running"}` |
| OpenAPI | `GET /docs` | 200 |
| 数据库 | 执行 `create_tables.py` 或 `select count(*) from risk_alerts;` | 无异常 |
| Redis | `redis-cli ping` | `PONG` |
| 静态目录 | `Test-Path backend\app\static\disposal` | 存在且可写；不存在时上传接口会自动 `mkdir` |
| LLM | `POST /risk/assess` 后看 `advice.llm_status` | `llm` 或 `fallback_no_key`/`fallback_error`（均可接受） |
| 日志 | uvicorn 控制台 | 无 `Traceback`；无 Key 明文 |

日志与证据：后端日志为标准输出；构建/测试证据写入 `evidence/`（命令、退出码、耗时），不写真实密钥。

## 5. 升级、回滚与备份

- **升级**：拉取代码 → `create_tables.py`（幂等补表）→ 重启后端 → `npm run build` 更新前端。无破坏性迁移（新增表/列均 `IF NOT EXISTS` 或 `create_all`）。
- **回滚**：保留上一版本代码与 `dist/`；数据库新增表可保留（旧版本不读取），无需 drop；如需清理，先备份再手工删表。
- **备份**：`pg_dump -Fc yolopest > yolopest_$(date +%Y%m%d).dump`；重点表 `users`、`risk_alerts`、`work_orders`、`detections`。上传文件同步备份 `backend/app/static/`。
- **恢复**：`pg_restore -d yolopest --clean --if-exists <dump>`；恢复后核对 `users` 行数与工单状态分布。

## 6. 已知限制与风险（如实记录）

| # | 问题 | 影响 | 处理建议 |
|---|---|---|---|
| L1 | `backend/Dockerfile` 的 `CMD` 使用 `gunicorn`，但 `backend/requirements.txt` 未声明 | Docker 后端镜像启动失败 | 用本手册的 `uvicorn` 本地路径；或由维护者在 requirements 增加 `gunicorn`（需评审） |
| L2 | 前端 `Dockerfile` 基于 `node:18-alpine`，实测环境为 Node 22 | 构建行为可能与本地不一致 | 以本地 `npm run build` 为准；Docker 路线先小范围验证 |
| L3 | 知识库为进程内缓存 | 修改 JSON 需重启后端生效 | 变更后重启；后续可加管理端刷新接口（需评审） |
| L4 | 无公开注册开关/角色审批流 | 注册用户默认 `user`；管理员需在用户管理页或 `PATCH /api/admin/users/{id}/role` 提升 | 生产环境先建管理员、限制网络入口 |
| L5 | 前端主 chunk ≈2.1 MB | 首屏加载偏慢 | 后续按路由 `lazy` + 手动 chunk（需 frontend 评审） |
| L6 | Redis 本机 6379 不可用 | 视频任务需远端 Redis | 配置 `REDIS_URL` 指向可用实例 |
| L7 | 模型权重不入库 | 新环境缺 `best.pt` 时后端启动失败（导入检测服务即加载模型） | 单独分发权重到 `backend/model_weights/` |

## 7. Docker（既有配置，未验证）

```bash
# 仓库根目录
docker-compose up --build
# 前端 http://localhost:80；后端 http://localhost:8000/docs
```

注意：

- `docker-compose.yml` 通过 `env_file: ./.env` 注入根 `.env`；请确认其中不含将提交到镜像的真实密钥（构建上下文会包含 `.env`，但 `.dockerignore` 未显式排除，属既有风险）。
- PostgreSQL 镜像为 `postgres:17.4-alpine`，Redis 为 `redis:7.4.2`，与实测的 PostgreSQL 17.11 / Redis 5.0.7 不完全一致。
- 若必须使用 Docker，请先修复 L1（gunicorn 声明）并在隔离环境验证，再作为交付证据。

## 8. 验证清单（部署后）

```powershell
# 1) 后端测试（cwd=backend）
& D:\anaconda\envs\yolov12\python.exe -m pytest tests -q          # B1 基线 96 passed/1 skipped；B4 主集 112 passed/1 skipped；B3 视频缺陷修复中，以 evidence 最新记录为准
# 2) 前端构建与 lint（cwd=frontend）
npm run build                                                      # exit 0
npm run lint                                                       # exit 0
# 3) 只读环境/仓库校验
cd ..
.\scripts\verify.ps1                                               # exit 0（42 项）
# 4) 文档检查
& D:\anaconda\envs\yolov12\python.exe scripts\check_docs.py        # exit 0
```

接口冒烟（需有效 token）：`GET /api/knowledge/pests` → 200；`POST /api/risk/assess` → 200 且 `advice.sections` 有 6 个键；`GET /api/risk/region-summary`（admin/operator）→ 200；工单全流程见 `docs/API.md` §7。
