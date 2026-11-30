# YoloPest 角色、模块、Docker 与 Git 改造文档

> 项目目录：`D:\studies\yolopest`
> 作业要求：`d:\study\高级软工\《高级软件工程》项目大作业要求.docx`
> 当前环境：PostgreSQL 已下载但未建库；Redis 位于 `192.168.42.26` 虚拟机；DeepSeek API Key 已配置；CUDA 已安装。

## 一、目标与选型说明

### 1. 项目目标

在保留 YOLOv12 害虫检测能力的基础上，把 YoloPest 改造成符合课程要求的完整软件工程项目：

- 后端保持 FastAPI。
- 前端保持 React + TypeScript。
- 增加管理员、操作员、普通用户三种角色。
- 补齐 8–10 个核心功能模块。
- 增加 PostgreSQL 数据库。
- 使用虚拟机中的 Redis 作为唯一工程支撑技术。
- 使用 DeepSeek API 提供 AI 分析。
- 支持 Docker 部署。
- 支持 Git 上传和规范提交。
- 补齐 Swagger、测试和课程文档。

### 2. 关于 FastAPI 的说明

课程文档列出的后端框架是 Spring Boot、Node.js、Django，FastAPI 不在字面清单中。

本项目采用 FastAPI 的理由：

- FastAPI 是 Python 生态主流 Web 框架。
- 自动生成 OpenAPI/Swagger，满足接口文档要求。
- 异步性能好，适合模型推理和视频任务。
- 与 YOLOv12、Ultralytics、OpenCV、PyTorch 天然兼容。
- 改造成本低于迁移到 Django 或 Spring Boot。

建议在《架构与详细设计文档》中单独写一节“后端框架选型说明”，提前向老师确认。

## 二、目标架构

```text
浏览器
  │
  ▼
Nginx / React 前端
  │  /api
  ▼
FastAPI 后端
  ├── YOLOv12 检测服务
  ├── DeepSeek AI 分析
  ├── PostgreSQL 业务数据库
  └── Redis（192.168.42.26）缓存与视频任务
```

Docker 部署拓扑：

```text
Docker Compose
  ├── frontend  : Nginx + React dist
  ├── backend   : FastAPI + YOLOv12 + CUDA
  └── postgres  : PostgreSQL 16/17

Docker 外部依赖
  └── Redis     : 192.168.42.26:6379
```

不把 Redis 放进 Docker Compose，直接连接虚拟机 Redis。

## 三、角色设计

### 1. 角色定义

| 角色 | 标识 | 权限 |
|---|---|---|
| 管理员 | `admin` | 用户管理、角色管理、模型配置、全部历史、统计分析、审计日志 |
| 操作员 | `operator` | 图片检测、批量检测、视频检测、查看全部检测历史、查看统计 |
| 普通用户 | `user` | 图片检测、批量检测、视频检测、查看自己的历史和个人资料 |

### 2. 当前代码基础

`backend/app/models/user.py` 已存在：

```python
is_superuser = Column(Boolean, default=False, nullable=False)
role = Column(String, default="user")
```

`backend/app/core/users.py` 已存在：

```python
current_active_user = fastapi_users.current_user(active=True)
current_superuser = fastapi_users.current_user(active=True, superuser=True)
```

因此最小改造方式是：

- 管理员：`is_superuser=True` 且 `role="admin"`。
- 操作员：`role="operator"`。
- 普通用户：`role="user"`。

### 3. 新增角色依赖

建议新增：

```text
backend/app/core/roles.py
```

代码示例：

```python
from fastapi import Depends, HTTPException
from app.models.user import User
from app.core.users import current_active_user


def require_roles(*allowed_roles: str):
    async def checker(user: User = Depends(current_active_user)) -> User:
        if user.role not in allowed_roles and not user.is_superuser:
            raise HTTPException(status_code=403, detail="无权访问该资源")
        return user
    return checker


require_admin = require_roles("admin")
require_operator = require_roles("admin", "operator")
require_user = require_roles("admin", "operator", "user")
```

## 四、功能模块设计

最终保留 10 个模块：

| 序号 | 模块 | 主要功能 | 对应角色 |
|---|---|---|---|
| 1 | 用户认证 | 注册、登录、JWT、退出 | 全部 |
| 2 | 用户与角色管理 | 用户列表、角色修改、启用禁用 | 管理员 |
| 3 | 图片检测 | 单张图片上传与害虫识别 | 全部 |
| 4 | 批量图片检测 | 多图上传、批量推理 | 全部 |
| 5 | 视频检测 | 视频上传、异步任务、进度查询 | 全部 |
| 6 | 检测历史 | 历史查询、详情、删除 | 用户看自己，管理员看全部 |
| 7 | 统计分析 | 检测次数、类别分布、耗时、置信度 | 全部/管理员 |
| 8 | 模型配置 | 模型路径、置信度、图片尺寸 | 管理员 |
| 9 | 审计日志 | 管理员操作、删除、配置修改 | 管理员 |
| 10 | 个人中心与系统设置 | 资料、密码、API Key 配置 | 全部/管理员 |

核心业务场景聚焦两个：

1. 害虫图像/视频智能检测。
2. 检测结果管理与统计分析。

## 五、后端代码修改清单

### 1. 配置与数据库

修改：

```text
backend/app/core/config.py
backend/app/core/database.py
backend/main.py
backend/create_tables.py
```

需要完成：

1. 从 `.env` 读取 `DATABASE_URL`、`REDIS_URL`、`SECRET_KEY`、`MODEL_PATH`、`CORS_ORIGINS`。
2. 增加 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`。
3. `create_tables.py` 删除 `Base.metadata.drop_all`。
4. `main.py` 的 CORS 改为读取环境变量。
5. FastAPI 增加标题、版本、描述。

### 2. 用户与角色

修改：

```text
backend/app/models/user.py
backend/app/schemas/user.py
backend/app/core/users.py
backend/app/api/api.py
```

新增：

```text
backend/app/core/roles.py
backend/app/api/admin.py
backend/app/schemas/admin.py
backend/scripts/create_admin.py
```

管理员接口：

| 方法 | 接口 | 说明 |
|---|---|---|
| GET | `/api/admin/users` | 用户分页列表 |
| PATCH | `/api/admin/users/{id}/role` | 修改角色 |
| PATCH | `/api/admin/users/{id}/active` | 启用/禁用 |
| DELETE | `/api/admin/users/{id}` | 删除用户 |
| GET | `/api/admin/stats/overview` | 系统总览 |
| GET | `/api/admin/history` | 全部检测历史 |
| GET | `/api/admin/audit-logs` | 审计日志 |
| GET | `/api/admin/model-config` | 查看模型配置 |
| PUT | `/api/admin/model-config` | 修改模型配置 |

### 3. 历史记录隔离

修改：

```text
backend/app/models/history.py
backend/app/routers/history.py
```

需要：

- `History` 增加 `user_id`。
- 所有历史接口增加 `current_active_user`。
- 普通用户只能查询和删除自己的历史。
- 管理员可以查询全部历史。

### 4. 检测接口权限

修改：

```text
backend/app/api/detection.py
backend/app/api/video.py
```

需要：

- 使用 `require_user` 或 `require_operator`。
- 记录检测发起用户。
- 增加检测耗时、模型版本、错误信息。

### 5. 新增模型与接口

新增：

```text
backend/app/models/audit.py
backend/app/models/model_config.py
backend/app/api/statistics.py
backend/app/api/model_config.py
backend/app/api/audit.py
backend/app/schemas/statistics.py
backend/app/schemas/model_config.py
backend/app/schemas/audit.py
```

在 `backend/app/api/router.py` 中注册：

```python
router.include_router(admin.router, prefix="/admin", tags=["Admin"])
router.include_router(statistics.router, prefix="/statistics", tags=["Statistics"])
router.include_router(model_config.router, prefix="/model-config", tags=["ModelConfig"])
router.include_router(audit.router, prefix="/audit", tags=["Audit"])
```

### 6. DeepSeek 配置

修改：

```text
backend/app/services/ai_analysis.py
backend/app/core/config.py
```

`.env` 增加：

```env
DEEPSEEK_API_KEY=你的key
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat
```

如果当前代码使用 OpenAI SDK，则设置：

```python
client = OpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)
```

## 六、前端代码修改清单

已有页面：

```text
frontend/src/pages/Home.tsx
frontend/src/pages/Login.tsx
frontend/src/pages/Register.tsx
frontend/src/pages/ImageDetection.tsx
frontend/src/pages/VideoDetection.tsx
frontend/src/pages/History.tsx
frontend/src/pages/Profile.tsx
frontend/src/pages/Statistics.tsx
```

新增页面：

```text
frontend/src/pages/admin/AdminDashboard.tsx
frontend/src/pages/admin/UserManagement.tsx
frontend/src/pages/admin/AuditLogs.tsx
frontend/src/pages/admin/ModelConfig.tsx
frontend/src/pages/admin/SystemSettings.tsx
```

新增组件与服务：

```text
frontend/src/components/admin/AdminLayout.tsx
frontend/src/components/admin/AdminRouteGuard.tsx
frontend/src/services/admin.ts
frontend/src/services/statistics.ts
frontend/src/services/audit.ts
```

需要修改：

- `frontend/src/App.tsx`：增加 `/admin/*` 路由。
- 当前用户 Context：保存 `role` 和 `is_superuser`。
- 菜单组件：管理员显示“后台管理”。
- 路由守卫：普通用户、操作员不能进入用户管理页。
- `frontend/src/services`：增加管理员接口调用。

## 七、PostgreSQL 建库

### 1. Docker 方式

`docker-compose.yml` 中的 PostgreSQL 会自动创建：

```env
POSTGRES_USER=yolopest
POSTGRES_PASSWORD=yolopest
POSTGRES_DB=yolopest
```

容器内连接：

```text
postgresql+asyncpg://yolopest:yolopest@postgres:5432/yolopest
```

### 2. 本机 PostgreSQL 方式

如果不用 Docker 的 PostgreSQL，则手动执行：

```sql
CREATE USER yolopest WITH PASSWORD 'yolopest';
CREATE DATABASE yolopest OWNER yolopest;
GRANT ALL PRIVILEGES ON DATABASE yolopest TO yolopest;
```

本机连接：

```text
postgresql+asyncpg://yolopest:yolopest@127.0.0.1:5432/yolopest
```

## 八、虚拟机 Redis 配置

虚拟机 Redis：`192.168.42.26:6379`

### 1. Redis 配置

`redis.conf`：

```conf
bind 0.0.0.0
protected-mode yes
requirepass 你的强密码
```

如果实验室是隔离网络，可以临时：

```conf
bind 0.0.0.0
protected-mode no
```

不建议在公网环境关闭保护模式。

### 2. 防火墙

只放行宿主机 IP 访问 6379 端口。

### 3. 连接测试

宿主机：

```powershell
redis-cli -h 192.168.42.26 -p 6379 -a 你的密码 ping
```

后端 `.env`：

```env
REDIS_URL=redis://:你的密码@192.168.42.26:6379/0
```

无密码：

```env
REDIS_URL=redis://192.168.42.26:6379/0
```

Docker 容器内测试：

```bash
docker exec -it yolopest-backend python -c "import redis; r=redis.Redis.from_url('redis://:密码@192.168.42.26:6379/0'); print(r.ping())"
```

## 九、Docker 部署

### 1. 目录结构

```text
yolopest/
  backend/
    Dockerfile
    requirements.txt
    requirements-docker.txt
  frontend/
    Dockerfile
    nginx.conf
  docker/
    postgres/init/01-init.sql
  docker-compose.yml
  .env
  .env.example
```

### 2. `.env.example`

```env
DEBUG=false
SECRET_KEY=replace-with-long-random-string

POSTGRES_USER=yolopest
POSTGRES_PASSWORD=yolopest
POSTGRES_DB=yolopest
DATABASE_URL=postgresql+asyncpg://yolopest:yolopest@postgres:5432/yolopest

REDIS_URL=redis://:你的密码@192.168.42.26:6379/0

DEEPSEEK_API_KEY=你的key
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat

MODEL_PATH=/app/model_weights/best.pt
IMG_SIZE=640
CONF_THRESH=0.5
CORS_ORIGINS=http://localhost,http://127.0.0.1,http://192.168.42.1
```

### 3. 后端 Dockerfile（GPU）

`backend/Dockerfile`：

```dockerfile
FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

COPY . .
RUN pip install -e ./ultralytics

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
```

`requirements-docker.txt` 中不要再安装 `torch` 和 `torchvision`，直接使用基础镜像中的版本，避免重复下载。

### 4. 前端 Dockerfile

`frontend/Dockerfile`：

```dockerfile
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```

`frontend/nginx.conf`：

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 600s;
        proxy_buffering off;
    }
}
```

### 5. docker-compose.yml

```yaml
services:
  postgres:
    image: postgres:16-alpine
    container_name: yolopest-postgres
    restart: unless-stopped
    env_file: .env
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./docker/postgres/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U yolopest -d yolopest"]
      interval: 5s
      timeout: 5s
      retries: 5

  backend:
    build: ./backend
    container_name: yolopest-backend
    restart: unless-stopped
    env_file: .env
    ports:
      - "8000:8000"
    volumes:
      - ./backend/model_weights:/app/model_weights
      - ./backend/app/static:/app/app/static
    depends_on:
      postgres:
        condition: service_healthy
    gpus: all

  frontend:
    build: ./frontend
    container_name: yolopest-frontend
    restart: unless-stopped
    ports:
      - "80:80"
    depends_on:
      - backend

volumes:
  postgres_data:
```

如果不使用 GPU，删除 `gpus: all`。

### 6. 启动

```powershell
cd D:\studies\yolopest
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

访问：

```text
前端：http://localhost
Swagger：http://localhost:8000/docs
```

### 7. 初始化数据库与管理员

```powershell
docker compose exec backend python create_tables.py
docker compose exec backend python scripts/create_admin.py
```

### 8. CUDA 验证

```powershell
docker compose exec backend python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))"
```

返回 `True` 表示 Docker 内可以使用 GPU。

Windows 需要：

- 最新 NVIDIA 驱动。
- Docker Desktop 使用 WSL2 后端。
- 支持 GPU 的 WSL2。

## 十、Git 上传

### 1. 初始化

```powershell
cd D:\studies\yolopest
git init
git branch -M main
```

### 2. `.gitignore`

```gitignore
.env
__pycache__/
*.py[cod]
.venv/
node_modules/
dist/
app/static/uploads/
app/static/annotated/
logs/
*.log
```

### 3. 模型权重

`best.pt` 约 10 MB，建议使用 Git LFS：

```powershell
git lfs install
git lfs track "*.pt"
git add .gitattributes
```

### 4. 提交与推送

```powershell
git add .
git commit -m "feat: add roles, admin modules and docker deployment"
git remote add origin https://github.com/zhengyi-song1116/-YOLOv12-.git
git push -u origin main
```

分支建议：

```text
main
develop
feature/rbac
feature/admin-module
feature/docker
feature/tests
```

## 十一、测试与覆盖率

新增：

```text
backend/pytest.ini
backend/tests/conftest.py
backend/tests/test_auth.py
backend/tests/test_admin_users.py
backend/tests/test_detection_api.py
backend/tests/test_history_auth.py
backend/tests/test_statistics_api.py
backend/tests/test_video_api.py
```

安装：

```powershell
pip install pytest pytest-asyncio pytest-cov httpx
```

运行：

```powershell
cd backend
pytest --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=75
```

## 十二、课程交付物

需要补齐：

1. 《需求规格说明书》PDF
2. 《架构与详细设计文档》PDF，含架构图、ER 图、接口设计、业务流程图
3. 《开发与测试文档》PDF，含测试用例、Bug 记录、覆盖率报告
4. 《部署与总结文档》PDF，含 Docker 部署、运维、完成度、创新点
5. 5–8 分钟演示视频
6. 测试账号和演示数据

## 十三、实施顺序

1. 修复 `create_tables.py` 和 CORS、SECRET_KEY。
2. 增加角色依赖和管理员账号脚本。
3. 给历史记录增加用户隔离。
4. 增加管理员、统计、模型配置和审计日志后端接口。
5. 增加 React 管理后台和路由守卫。
6. 增加 pytest 测试和覆盖率。
7. 增加 Dockerfile、Nginx 和 docker-compose。
8. 连接 PostgreSQL 和虚拟机 Redis。
9. 验证 CUDA 和 DeepSeek API。
10. 初始化 Git、提交并推送到 GitHub。
11. 完成四类课程文档和演示视频。

## 十四、验收清单

- [ ] Swagger `http://localhost:8000/docs` 可访问。
- [ ] PostgreSQL 用户和数据库已创建。
- [ ] 虚拟机 Redis 可以从宿主机和 Docker 容器访问。
- [ ] Docker 内 `torch.cuda.is_available()` 为 `True`。
- [ ] DeepSeek API 可以正常调用。
- [ ] 三种角色权限正确。
- [ ] 普通用户只能看自己的历史。
- [ ] 管理员可以管理用户和查看统计。
- [ ] 图片、批量、视频检测正常。
- [ ] pytest 覆盖率 ≥75%。
- [ ] Docker Compose 一键启动。
- [ ] Git 仓库有规范提交记录。
- [ ] 四类 PDF 文档和演示视频完成。
