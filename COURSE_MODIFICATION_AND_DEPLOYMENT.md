# YoloPest 课程适配改造与实地部署方案

> 本地目录：`D:\studies\yolopest`
> 当前状态：FastAPI + React + YOLOv12 + PostgreSQL + Redis，已包含 `best.pt` 模型权重。

## 一、当前项目与课程要求对照

| 课程要求 | 当前状态 | 需要补充 |
|---|---|---|
| Python 为主 | 已满足，FastAPI + Python | 无 |
| Web 端 | 已满足，React 18 + TypeScript + Vite | 补管理员页面 |
| 主流前端框架 | 已满足，React | 无 |
| 后端框架 | FastAPI 为主流 Python 框架，但课程文档字面写的是 Django/Spring Boot/Node.js | 需要老师认可，或在文档中说明 FastAPI 为 Python 主流框架 |
| 自动 Swagger | 已满足，`http://localhost:8000/docs` | 增加接口 summary、tags、response_model |
| 计算机视觉 | 已满足，YOLOv12 害虫检测 | 无 |
| 1-2 个核心场景 | 已满足：害虫图像检测、视频/批量检测分析 | 可继续聚焦这两个场景 |
| 8-10 个模块 | 当前约 8 个 | 补用户管理、模型配置、审计日志等 |
| 2 种以上角色 | 部分满足，User 已有 `role` 和 `is_superuser` | 补管理员接口和前端后台 |
| 工程支撑技术 | 已满足，Redis 用于视频任务和缓存 | 只保留 Redis，不引入其他中间件 |
| 不需要 Docker | 满足，Docker 只是可选 | 使用本地 PostgreSQL + Redis 原生部署 |
| Git | 当前下载快照不含 `.git` | 执行 `git init` 并提交 |
| 测试工具 | 缺失 | 补 pytest + pytest-asyncio + pytest-cov |
| 部署文档 | 不完整 | 按本文档补部署说明 |

## 二、必须先修复的高风险问题

### 1. `backend/create_tables.py` 会删除全部表

当前代码包含：

```python
await conn.run_sync(Base.metadata.drop_all)
await conn.run_sync(Base.metadata.create_all)
```

这在实地部署时会清空已有数据，必须删除 `drop_all`。

建议改为：

```python
async with engine.begin() as conn:
    await conn.run_sync(Base.metadata.create_all)
```

同时把硬编码的 PostgreSQL 地址改为读取配置：

```python
from app.core.config import get_settings
settings = get_settings()
DATABASE_URL = settings.DATABASE_URL
```

文件：

- `backend/create_tables.py`

### 2. 历史记录接口没有登录和用户隔离

当前 `backend/app/routers/history.py` 中：

- 创建、查询、删除历史记录都没有 `current_user` 依赖。
- 所有用户看到同一份历史记录。
- 删除和清空接口没有权限限制。

需要修改：

1. `backend/app/models/history.py` 增加 `user_id` 字段和索引。
2. `backend/app/routers/history.py` 所有接口增加 `current_user: User = Depends(current_active_user)`。
3. 查询历史时增加 `where(History.user_id == current_user.id)`。
4. 删除单条历史时同时校验 `user_id`。
5. 清空历史时只删除当前用户的数据。

### 3. CORS 和 SECRET_KEY 不适合部署

文件：

- `backend/main.py`
- `backend/app/core/config.py`

需要：

- 把允许的前端地址写入 `CORS_ORIGINS` 环境变量。
- 生产环境改成实际 IP 或域名，例如 `http://192.168.1.20`。
- 替换默认 `SECRET_KEY`。
- 生产环境 `DEBUG=false`。

### 4. 管理员账号没有正式创建流程

当前 User 模型已有：

```python
role = Column(String, default="user")
is_superuser = Column(Boolean, default=False, nullable=False)
```

但注册接口固定创建普通用户，管理员只能手动改数据库。

建议新增：

```text
backend/scripts/create_admin.py
```

功能：

1. 读取管理员邮箱和密码。
2. 如果用户不存在，创建用户。
3. 设置 `is_superuser=True`、`role="admin"`。
4. 输出创建结果。

## 三、需要新增或修改的后端代码

### 1. 用户与角色

已有文件：

- `backend/app/models/user.py`
- `backend/app/core/users.py`
- `backend/app/schemas/user.py`
- `backend/app/api/api.py`

需要修改：

- `backend/app/models/user.py`：确认 `role` 字段存在，建议索引。
- `backend/app/schemas/user.py`：增加 `role` 字段。
- `backend/app/core/users.py`：增加 `current_admin` 依赖，可直接使用已有的 `current_superuser`。
- `backend/app/api/api.py`：把 `/admin-route` 占位接口替换为正式管理员路由。

建议新增：

```text
backend/app/api/admin.py
backend/app/schemas/admin.py
```

管理员接口：

| 方法 | 接口 | 作用 |
|---|---|---|
| GET | `/api/admin/users` | 分页查询用户 |
| GET | `/api/admin/users/{user_id}` | 查看用户详情 |
| PATCH | `/api/admin/users/{user_id}/role` | 修改角色 |
| PATCH | `/api/admin/users/{user_id}/active` | 启用/禁用用户 |
| DELETE | `/api/admin/users/{user_id}` | 删除用户 |
| GET | `/api/admin/stats/overview` | 用户数、检测次数、视频任务数 |
| GET | `/api/admin/history` | 查看全部检测历史 |
| GET | `/api/admin/audit-logs` | 查看审计日志 |
| GET | `/api/admin/model-config` | 查看模型配置 |
| PUT | `/api/admin/model-config` | 修改置信度、图片尺寸等配置 |

### 2. 审计日志

建议新增模型：

```text
backend/app/models/audit.py
```

表字段建议：

- `id`
- `user_id`
- `action`
- `target_type`
- `target_id`
- `detail`
- `ip_address`
- `created_at`

记录以下操作：

- 管理员登录
- 修改用户角色
- 禁用/启用用户
- 删除用户
- 修改模型配置
- 删除全部历史记录

### 3. 模型配置

建议新增模型：

```text
backend/app/models/model_config.py
```

字段建议：

- `id`
- `model_name`
- `model_path`
- `conf_threshold`
- `img_size`
- `updated_by`
- `updated_at`

当前 `best.pt` 已存在，部署时只需要把 `MODEL_PATH` 指到：

```text
D:/studies/yolopest/backend/model_weights/best.pt
```

### 4. 统计报表

建议新增：

```text
backend/app/api/statistics.py
```

接口：

- 最近 7 天检测次数。
- 图片检测和视频检测数量。
- 每种害虫类别出现次数。
- 平均检测耗时。
- 平均置信度。

### 5. Swagger 文档完善

FastAPI 已自动生成 Swagger，但需要补充：

- `main.py` 中 `FastAPI(title=..., description=..., version=...)`。
- 每个 router 增加 `tags`、`summary`、`description`。
- 使用 `response_model` 声明返回结构。

访问地址：

```text
http://localhost:8000/docs
```

### 6. 测试工具

当前没有项目测试。建议新增：

```text
backend/pytest.ini
backend/tests/conftest.py
backend/tests/test_auth.py
backend/tests/test_admin_users.py
backend/tests/test_detection_api.py
backend/tests/test_history_auth.py
backend/tests/test_video_api.py
backend/tests/test_statistics_api.py
```

依赖增加：

```text
pytest
pytest-asyncio
pytest-cov
httpx
```

运行：

```powershell
cd D:\studies\yolopest\backend
pytest --cov=app --cov-report=term-missing --cov-fail-under=75
```

## 四、需要新增或修改的前端代码

已有页面：

- `frontend/src/pages/Home.tsx`
- `frontend/src/pages/Login.tsx`
- `frontend/src/pages/Register.tsx`
- `frontend/src/pages/ImageDetection.tsx`
- `frontend/src/pages/VideoDetection.tsx`
- `frontend/src/pages/History.tsx`
- `frontend/src/pages/Profile.tsx`
- `frontend/src/pages/Statistics.tsx`

建议新增：

```text
frontend/src/pages/admin/AdminUsers.tsx
frontend/src/pages/admin/AdminStats.tsx
frontend/src/pages/admin/AdminModel.tsx
frontend/src/pages/admin/AdminAuditLogs.tsx
frontend/src/components/admin/AdminLayout.tsx
frontend/src/components/admin/AdminRouteGuard.tsx
frontend/src/services/admin.ts
```

需要修改：

- `frontend/src/App.tsx`：增加 `/admin/*` 路由。
- 现有菜单布局：增加“后台管理”入口。
- 当前用户 Context：保存 `is_superuser` 和 `role`。
- 路由守卫：普通用户不能进入后台管理。
- `frontend/src/services`：补管理员接口调用。

角色设计：

| 角色 | 权限 |
|---|---|
| admin | 用户管理、模型配置、审计日志、全部历史、系统统计 |
| user | 图片检测、批量检测、视频检测、个人历史、个人统计 |

## 五、最终模块规划

1. 用户注册与登录
2. JWT 身份认证
3. 用户与角色管理
4. 图片害虫检测
5. 批量图片检测
6. 视频检测与异步任务
7. 检测历史管理
8. 检测统计分析
9. 模型配置管理
10. 审计日志与系统设置

核心业务场景保持两个：

1. 害虫图像/视频智能检测
2. 检测结果管理与统计分析

## 六、实地部署方案

### 方案 A：Windows 现场部署

适用场景：实验室电脑、教室演示机、办公室内网服务器。

#### 1. 安装基础软件

| 软件 | 版本 | 用途 |
|---|---|---|
| Python | 3.10 / 3.11 | 后端运行 |
| Node.js | 20 LTS | 前端构建 |
| PostgreSQL | 16/17 | 业务数据库 |
| Redis | 7.x / Memurai | 视频任务和缓存 |
| Nginx for Windows | 可选 | 生产静态文件服务 |

#### 2. 创建数据库

```sql
CREATE USER yolopest WITH PASSWORD 'yolopest';
CREATE DATABASE yolopest OWNER yolopest;
```

#### 3. 配置后端环境变量

新建：

```text
D:\studies\yolopest\backend\.env
```

内容示例：

```env
DEBUG=false
SECRET_KEY=please-change-to-a-long-random-string
DATABASE_URL=postgresql+asyncpg://yolopest:yolopest@127.0.0.1:5432/yolopest
REDIS_URL=redis://127.0.0.1:6379/0
MODEL_PATH=D:/studies/yolopest/backend/model_weights/best.pt
IMG_SIZE=640
CONF_THRESH=0.5
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://192.168.1.20
OPENAI_API_KEY=
```

#### 4. 安装后端依赖

```powershell
cd D:\studies\yolopest\backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .\ultralytics
```

如果需要减小体积，可安装 CPU 版 PyTorch：

```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

#### 5. 初始化数据库

先修复 `create_tables.py`，删除 `drop_all`，再运行：

```powershell
python create_tables.py
python scripts\create_admin.py
```

#### 6. 启动后端

```powershell
uvicorn main:app --host 0.0.0.0 --port 8000
```

验证：

```text
http://127.0.0.1:8000/docs
```

生产环境建议使用 NSSM 注册为 Windows 服务，避免关闭终端后服务停止。

#### 7. 构建前端

```powershell
cd D:\studies\yolopest\frontend
npm install
npm run build
```

构建产物：

```text
D:\studies\yolopest\frontend\dist
```

#### 8. Nginx 配置

示例：

```nginx
server {
    listen 80;
    server_name 192.168.1.20;

    root D:/studies/yolopest/frontend/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 600s;
    }
}
```

#### 9. 放行防火墙

```powershell
New-NetFirewallRule -DisplayName "YoloPest Web" -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow
```

### 方案 B：Linux 服务器部署

适用场景：实验室服务器、云主机、内网 Ubuntu 服务器。

#### 1. 安装依赖

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip nginx postgresql redis-server
```

#### 2. 创建数据库

```bash
sudo -u postgres psql
CREATE USER yolopest WITH PASSWORD 'yolopest';
CREATE DATABASE yolopest OWNER yolopest;
\q
```

#### 3. 后端部署

```bash
cd /opt/yolopest/backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e ./ultralytics
python create_tables.py
python scripts/create_admin.py
```

#### 4. systemd 服务

新建：

```text
/etc/systemd/system/yolopest.service
```

内容：

```ini
[Unit]
Description=YoloPest FastAPI Service
After=network.target postgresql.service redis-server.service

[Service]
User=www-data
WorkingDirectory=/opt/yolopest/backend
EnvironmentFile=/opt/yolopest/backend/.env
ExecStart=/opt/yolopest/backend/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启动：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now yolopest
sudo systemctl status yolopest
```

注意：YOLO 模型常驻内存，`--workers` 建议保持 1，避免重复加载模型和显存占用。

#### 5. 前端部署

```bash
cd /opt/yolopest/frontend
npm install
npm run build
sudo cp -r dist/* /var/www/yolopest/
```

#### 6. Nginx

```nginx
server {
    listen 80;
    server_name your-server-ip;

    root /var/www/yolopest;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 600s;
    }
}
```

重启：

```bash
sudo nginx -t
sudo systemctl restart nginx
```

## 七、部署后的验收步骤

1. 打开 `http://服务器IP/docs`，确认 Swagger 可访问。
2. 注册普通用户并登录。
3. 上传害虫图片，确认返回检测框和标注图。
4. 上传视频，确认 Redis 任务状态可查询。
5. 查询历史记录，确认只能看到自己的数据。
6. 使用管理员账号进入后台，确认能管理用户和查看统计。
7. 修改模型置信度，确认检测结果变化。
8. 运行 pytest，确认覆盖率 ≥75%。
9. 检查 Nginx、PostgreSQL、Redis、uvicorn 服务是否为开机自启。

## 八、备份与运维

### PostgreSQL 备份

```bash
pg_dump -U yolopest yolopest > yolopest_$(date +%Y%m%d).sql
```

### 恢复

```bash
psql -U yolopest yolopest < yolopest_20261009.sql
```

### 模型备份

```text
backend/model_weights/best.pt
```

### 日志

- 后端：uvicorn 日志或 systemd journal。
- 前端/Nginx：`/var/log/nginx/access.log`、`/var/log/nginx/error.log`。
- 建议增加应用日志文件，记录检测耗时、失败原因和管理员操作。

## 九、最终建议

按课程要求，最小改造顺序是：

1. 修复 `create_tables.py`。
2. 增加历史记录用户隔离。
3. 增加管理员账号创建脚本。
4. 增加管理员用户管理、统计、模型配置和审计日志。
5. 增加前端后台管理页面和路由守卫。
6. 增加 pytest 测试和覆盖率。
7. 初始化 Git 并建立 main/develop/feature 分支。
8. 按本文档完成 Windows 或 Linux 实地部署。

这样可以在保留 YOLOv12 检测能力的前提下，补足多角色、8-10 模块、Swagger、测试和部署要求。
