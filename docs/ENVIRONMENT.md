# 环境说明（实测基线，M1 固化）

> 本文件由 build 成员在 M1「仓库引导与环境基线固化」中实测生成。
> 实测时间：2026-11-29 16:48–16:52（Asia/Shanghai）。
> 原始探针输出：`evidence/env/env-probe.json`、`evidence/env/probe-run.log`、
> `evidence/llm/deepseek-live.json`、`evidence/build/baseline.md`。

## 1. 仓库副本

| 项 | 实测事实 |
|---|---|
| 源仓库（只读） | `D:\studies\yolopest` |
| 工作仓库（可写） | `D:\dsstudy\yolopest` |
| 复制方式 | `robocopy D:\studies\yolopest D:\dsstudy\yolopest /E /XD .venv .conda __pycache__ .pytest_cache /XF *.pyc` |
| 复制结果 | 退出码 **1**（robocopy 语义：成功复制文件）；2465 个目录、31755 个文件、211.93 MB；耗时 **43.8 s**；FAILED=0 |
| 排除项 | `.venv/`、`.conda/`、`__pycache__/`、`*.pyc`、`.pytest_cache/`（缓存类，可重建） |
| 保留项 | `frontend/node_modules/`（198.9 MB，31755 个文件中绝大部分）、`backend/model_weights/best.pt`（9.9 MB）、根 `.env` |
| 复制后核验 | `.env`、`frontend/node_modules`、`backend/model_weights/best.pt` 均存在；`.venv`/`.conda` 不存在；`*.pyc`=0、`__pycache__`=0 |
| 证据 | `evidence/env/robocopy.log`（robocopy 日志副本） |

## 2. 工具链版本（实测命令输出）

| 组件 | 版本 / 事实 | 实测命令 |
|---|---|---|
| 后端 Python | **3.11.17**（Anaconda，MSC v.1942 64-bit） | `D:\anaconda\envs\yolov12\python.exe -c "import sys;print(sys.version)"` |
| FastAPI | **0.115.11** | `python -m pip list` / `evidence/env/env-probe.json` |
| SQLAlchemy | 2.0.38 | 同上 |
| asyncpg | 0.30.0 | 同上 |
| openai | 1.68.0 | 同上 |
| pydantic | 2.10.6 | 同上 |
| redis（客户端） | 5.0.1 | 同上 |
| torch | 2.6.0+cpu | 同上 |
| torchvision | 0.21.0 | `pip list` |
| OpenCV | 4.11.0（`opencv-python-headless`） | 同上 |
| httpx | 0.28.1 | 同上 |
| pytest | **9.2.0** | `python -m pytest --version` |
| pytest-cov / pytest-asyncio | 7.1.0 / 1.5.0 | `pip list` |
| Node.js | **v22.22.1**（`D:\nodejs\node.exe`） | `node --version` |
| npm | **10.9.4** | `npm --version` |
| git | 2.56.0.windows.4 | `git --version` |
| 文档/报告 Python | 3.12.14，含 python-docx 1.2.0（路径见契约 §1） | 已核验可执行 |

## 3. PostgreSQL（实测连接与 schema 生命周期）

| 项 | 实测值 |
|---|---|
| 服务版本 | **PostgreSQL 17.11** |
| 连接串 | `postgresql://yolopest:***@localhost:5432/yolopest`（口令已脱敏） |
| 连接耗时 | 136.5 ms（新建连接 + `SHOW server_version`） |
| 现有数据 | `public.users` 表存在，**2 行**（未做任何写操作，保持原状） |
| schema 创建/删除 | 创建 `m1_probe_<随机后缀>` → 建表 → 插入 1 行 → `DROP SCHEMA ... CASCADE`，**16.7 ms**；删除后 schema 计数 = 0 |
| 账号权限 | 用户 `yolopest` 可建/删 schema；按契约不可建库 |
| 测试库策略 | 每个测试会话建独立 schema（如 `test_<随机后缀>`）并在 `search_path` 指向它，结束 `DROP SCHEMA ... CASCADE` |

## 4. Redis（实测）

| 项 | 实测值 |
|---|---|
| 地址 | `redis://:***@192.168.42.26:6379/0`（口令已脱敏） |
| ping | **True**，往返 23.8 ms |
| 服务端版本 | **Redis 5.0.7**，standalone，Linux 3.10.0-1160.119.1.el7.x86_64 |
| 备注 | 本机 `localhost:6379` 不可用；视频处理端到端验证使用该远端实例 |

## 5. 外网与 DeepSeek（实测）

| 项 | 实测值 |
|---|---|
| pypi.org | HTTP **200**，1828.7 ms |
| registry.npmjs.org | HTTP **200**，1758.4 ms |
| `https://api.deepseek.com` | HTTP **401**（无鉴权请求，证明网络可达、TLS 正常），181.1 ms |
| DeepSeek `deepseek-chat` 最小调用 | **成功**：HTTP 200，456.3 ms，返回“收到”，usage=11 tokens（prompt 10 + completion 1），`finish_reason=stop`，响应头 `model=deepseek-flash`（服务端映射） |
| Key 处理 | 仅记录 `len=35,prefix=sk-***`；日志/证据不出现完整 Key |
| 前端 registry | `frontend/.npmrc` 指向 `registry.npmmirror.com`；`npm audit` 必须加 `--registry=https://registry.npmjs.org` |

## 6. 密钥与忽略策略

- 根 `.env` 与 `backend/.env.development` 含真实 `DEEPSEEK_API_KEY` / 数据库口令。
  二者**保留在磁盘但不入库**（`backend/.env.development` 是原项目自带文件，因含真实 Key 追加忽略；契约 §9.2 禁止密钥入库）。
- **安全处置**：原项目 `backend/.env.example` 第 27 行误写了真实 `DEEPSEEK_API_KEY`。
  复制后已替换为占位符 `sk-replace-with-your-own-deepseek-api-key`，并**重建 git 历史**确保密钥未进入任何 commit。
  最终回写原项目时需同步修正该文件（原项目为只读，由队长执行）。
- `.gitignore` 覆盖：`.env`、`.env.local`、`.env.*.local`、`backend/.env.development`、
  `.venv/`、`.conda/`、`__pycache__/`、`*.pyc`、`.pytest_cache/`、`node_modules/`、
  `frontend/dist/`、`*.tsbuildinfo`、`backend/model_weights/*.pt`、`backend/app/static/disposal/`。
- 模型权重 `backend/model_weights/best.pt` 不入库（本地保留，仓库内仅需存在即可运行）。

## 7. 复现方式

```powershell
# 环境探针（PostgreSQL / Redis / 外网 / 库版本）
D:\anaconda\envs\yolov12\python.exe D:\dsstudy\yolopest\evidence\env\probe_env.py

# DeepSeek 最小调用（读取根 .env，输出脱敏 JSON）
D:\anaconda\envs\yolov12\python.exe D:\dsstudy\yolopest\evidence\llm\deepseek_smoke.py

# 后端测试
cd D:\dsstudy\yolopest\backend
D:\anaconda\envs\yolov12\python.exe -m pytest tests -q

# 前端构建与静态检查
cd D:\dsstudy\yolopest\frontend
npm run build
npm run lint
```

## 8. M2 构建与依赖治理补充（2026-11-29 实测）

| 项 | 事实 |
|---|---|
| 构建脚本 | `scripts/build.ps1`（clean→compile→test→package，失败即停、阶段计时）；`scripts/verify.ps1`（只读，42 项校验） |
| 版本文件 | `VERSION=1.0.0`，产物 `dist/yolopest-1.0.0.zip` |
| 构建执行策略 | 本机 DSH 终端直接 `& .\scripts\build.ps1` 会因执行策略失败，需 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File` |
| 前端构建状态 | frontend F1 修复后 `npm run build` 通过（compile 阶段 25.06 s，vite 内部 19.50 s）；`npm run lint` 通过（独立克隆 5.16 s） |
| 前端构建配置 | `vite.config.ts` 已设 `target:'esnext'`、`minify:'terser'`、`sourcemap:false`（规避宿主机 esbuild 大输入临时文件问题），terser 5.39.0 随依赖存在 |
| 依赖审计工具 | `pip-audit==2.10.1`（需 `PYTHONUTF8=1` 读取中文注释的 requirements）；npm 10.9.4 自带 audit |
| npm 依赖树 | 1386 节点 / 542 唯一包 / 25 直接 / 517 传递 / 最大深度 9 |
| node_modules | 198.9 MB / 31,322 文件（M2 时点） |
| npm 漏洞基线 | 25 个（1 critical/16 high/5 moderate/3 low），官方 registry |
| pip 漏洞基线 | 87 包中 8 个有漏洞，共 156 条 |
| pnpm | DSH runtime 自带 **11.28.5**（`...\dependencies\pnpm\bin\pnpm.cjs`，用 node 运行），未加入 PATH；本项目未采用 |
| CI | `.github/workflows/ci.yml`（backend pytest+coverage / frontend npm ci+build+lint）；YAML 实测可解析 |
| Dependabot | `.github/dependabot.yml`（npm `/frontend`、pip `/backend`，weekly、PR 上限 5、patch 分组、忽略 major） |

详见 `docs/BUILD.md`、`evidence/build/build-script.md`、`evidence/build/comparison.md`、
`evidence/deps/vuln-report.md`、`evidence/deps/dependabot-pr.md`。
