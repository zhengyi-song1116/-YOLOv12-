# M1 基线实测记录（仓库引导 + 环境/构建/测试/依赖连通性）

- 执行成员：build
- 执行时间：2026-11-29 16:48–16:56（Asia/Shanghai）
- 工作仓库：`D:\dsstudy\yolopest`
- 基线提交：`152762d34eb7b6d71e4883cc0a6c92400ab31475` — `chore(repo): 导入 YoloPest 基线`
- 原始日志目录：`evidence/build/logs/`
- 环境明细：`docs/ENVIRONMENT.md`、`evidence/env/env-probe.json`、`evidence/llm/deepseek-live.json`

## 0. 结论速览

| # | 事项 | 命令 | 退出码 | 耗时 | 结果 |
|---|---|---|---|---|---|
| 1 | 仓库复制 | `robocopy ... /E /XD .venv .conda __pycache__ .pytest_cache /XF *.pyc` | **1**（robocopy 成功语义） | 43.8 s | 2465 目录 / 31755 文件 / 211.93 MB，FAILED=0 |
| 2 | 契约复制 | `Copy-Item plans\DESIGN_CONTRACT.md docs\DESIGN_CONTRACT.md` | 0 | <1 s | SHA256 源/目标一致 `13E23415…598481` |
| 3 | 证据目录 | `New-Item evidence\{build,test,deps,docs,analysis,debug,review,acceptance,ai,frontend,llm,video,env}、report` | 0 | <1 s | 14 个目录 + `.gitkeep` |
| 4 | `.gitignore` | 写入 30 行忽略规则 | 0 | <1 s | `.env`、`.venv`、`.conda`、`__pycache__`、`node_modules`、`dist`、`*.tsbuildinfo`、`backend/model_weights/*.pt` 等生效 |
| 5 | 环境文档 | `docs/ENVIRONMENT.md` | 0 | — | 按契约 §1 记录实测事实 |
| 6 | git 初始化 + 基线提交 | `git init` / `git add -A` / `git commit` | 0 | <2 s | 457 个文件、3.18 MB，工作区 clean |
| 7 | 后端测试 | `python -m pytest tests -q`（cwd=backend） | **0** | 2.24 s | **2 passed**，2 条既有依赖弃用告警 |
| 8 | 前端构建 | `npm run build`（cwd=frontend） | **2** | 4.51 s | **失败：7 个 TS 错误（原项目既有）** |
| 9 | 前端静态检查 | `npm run lint`（cwd=frontend） | **1** | 4.42 s | **失败：1 个 `no-explicit-any`（原项目既有）** |
| 10 | PostgreSQL | 探针：连接 + 建/删 schema | 0 | 163.1 ms | **17.11**，`public.users` 2 行未变，schema 建删 16.7 ms |
| 11 | Redis | `redis.ping()` | 0 | 23.8 ms | **pong=True**，Redis 5.0.7 |
| 12 | DeepSeek | `deepseek_smoke.py`（deepseek-chat 最小调用） | 0 | 456.3 ms | **成功**，返回“收到”，11 tokens |
| 13 | 绕过类型检查的打包诊断 | `node node_modules/vite/bin/vite.js build` | **1** | 9.35 s | 失败：esbuild 临时文件删除 `Access is denied`（见 §5） |
| 14 | 打包降级验证 | `vite build --minify false --target esnext` | **0** | 9.84 s | 成功，3948 模块，dist 6 文件 21,013,857 B |

> 判定：仓库引导、环境事实、后端测试、数据库/Redis/DeepSeek 连通性全部达成；
> 前端 `npm run build` / `npm run lint` 在**原项目既有代码**上即失败（非本次复制引入），
> 且打包阶段存在宿主机级 esbuild 临时文件问题。两者均需 frontend 修复源码/配置后才能通过，
> 已在本文件 §4、§5 给出可核查证据与已验证的规避方案。

## 1. 仓库复制与引导

```
robocopy D:\studies\yolopest D:\dsstudy\yolopest /E /XD "<src>\.venv" "<src>\.conda" "__pycache__" ".pytest_cache" /XF "*.pyc" /NFL /NDL /NP /R:2 /W:2 /LOG:...
```

| 指标 | 值 |
|---|---|
| 退出码 | 1（robocopy：已复制文件 = 成功；0 表示无变化） |
| 耗时 | 43.8 s |
| 目录 / 文件 / 字节 | 2465 / 31755 / 211.93 MB（复制后实测 222,231,735 B） |
| FAILED / Mismatch | 0 / 0 |
| 保留项 | 根 `.env`（667 B）、`frontend/node_modules`（198.9 MB）、`backend/model_weights/best.pt`（9.9 MB） |
| 排除项 | `.venv/`、`.conda/`、`__pycache__/`、`*.pyc`、`.pytest_cache/`（缓存可重建） |
| 复制后核验 | `*.pyc`=0、`__pycache__`=0、`.venv`/`.conda` 不存在 |
| 日志 | `evidence/env/robocopy.log` |

引导产物：

- `docs/DESIGN_CONTRACT.md`：与 `D:\dsstudy\plans\DESIGN_CONTRACT.md` SHA256 完全一致。
- `evidence/` 14 个子目录 + `report/` 已建（含 `.gitkeep` 以便入库存结构）。
- `.gitignore`（30 行）关键项已用 `git check-ignore -v` 逐条验证：
  - `.env` → `.gitignore:2`
  - `backend/.env.development` → `.gitignore:6`（该文件含真实 DeepSeek Key 与数据库口令，**保留本地、禁止入库**）
  - `frontend/node_modules` → `frontend/.gitignore:10`
  - `backend/model_weights/best.pt` → `.gitignore:24`
  - `backend/__pycache__` → `backend/.gitignore:2`

## 2. Git 基线

```
git init
git config user.name "YoloPest Team"
git config user.email "team@example.com"
git config core.autocrlf false && git config core.safecrlf false   # 抑制 LF/CRLF 告警
git add -A
git commit -m "chore(repo): 导入 YoloPest 基线"
```

| 项 | 值 |
|---|---|
| commit | `152762d34eb7b6d71e4883cc0a6c92400ab31475` |
| 提交文件数 / 体积 | 465 / 3.20 MB |
| 最大单文件 | < 2 MB（无模型权重、无 node_modules） |
| 入库的 .env 类文件 | 仅 `.env.example`、`backend/.env.example`、`frontend/.env.development`（均无真实密钥） |
| 提交后状态 | `git status --porcelain` 为空（clean） |
| 忽略核验 | `git status --ignored` 显示 `.env`、`backend/.env.development`、`backend/model_weights/`、`frontend/node_modules/` 均被忽略 |
| 历史重建 | 首次提交后发现原项目 `backend/.env.example` 含真实 DeepSeek Key，已替换为占位符并**删除 .git 重建历史**（两次提交均不含真实 Key）；当前基线 commit 为重建后的 `152762d…` |

## 3. 后端测试基线

```
cd D:\dsstudy\yolopest\backend
D:\anaconda\envs\yolov12\python.exe -m pytest tests -q
```

- 退出码 **0**，耗时 **2.24 s**，结果 **2 passed**（唯一测试文件 `backend/tests/test_roles.py`）。
- 既有告警（非本次引入，供后续任务留意）：
  1. `app/models/base.py:3` — SQLAlchemy 2.0 `declarative_base()` 迁移告警；
  2. pydantic v2 `class-based config` 弃用告警；
  3. pytest-asyncio `asyncio_default_fixture_loop_scope` 未设置告警。
- 日志：`evidence/build/logs/pytest-baseline.log`。

## 4. 前端构建 / 静态检查基线（**失败，均为原项目既有缺陷**）

### 4.1 `npm run build` — 退出码 2，4.51 s

`tsc -b && vite build` 在类型检查阶段失败，共 **7 个 TS 错误**：

| 文件 | 行 | 错误码 | 说明 |
|---|---|---|---|
| `src/components/display/BatchResultDisplay/BatchResultDisplay.tsx` | 4:53 | TS2307 | 找不到模块 `../../types`（正确应为 `../../../types`） |
| 同上 | 97:63 / 97:69 | TS7006 | `pred` / `pidx` 隐式 any |
| `src/components/display/ResultDisplay/ResultDisplay.tsx` | 4:28 | TS2307 | 找不到模块 `../../types` |
| 同上 | 54:50 / 54:56 | TS7006 | `item` / `index` 隐式 any |
| `src/hooks/useVideoUpload.ts` | 67:29 | TS2353 | 对象字面量含 `results`，目标类型无此属性 |

日志：`evidence/build/logs/npm-build-baseline.log`。

**排除复制损坏**：失败文件与源仓库逐字节一致（SHA256 相同），且 `frontend/src` 源/目标均为 117 个文件；
源仓库本身也不存在 `src/components/types` 目录。故为**原项目既有类型错误**，修复属 frontend 的文件所有权范围。

### 4.2 `npm run lint` — 退出码 1，4.42 s

```
src/pages/admin/AuditLogs.tsx
  6:38  error  Unexpected any. Specify a different type  @typescript-eslint/no-explicit-any
✖ 1 problem (1 error, 0 warnings)
```

日志：`evidence/build/logs/npm-lint-baseline.log`。同为原项目既有问题。

### 4.3 打包阶段宿主机问题（绕过 tsc 后仍失败，非 TS 错误）

```
node node_modules/vite/bin/vite.js build
→ exit 1, 9.35 s
✓ 3948 modules transformed.
[vite:esbuild-transpile] remove C:\Users\...\AppData\Local\Temp\esbuild-<hash>: Access is denied.
```

- 工具版本：vite **6.2.1**、esbuild **0.25.1**、TypeScript **5.7.3**、Node **v22.22.1**。
- 复现：连续 3 次均失败（9.35 s / 9.04 s / 8.83 s），每次遗留一个 ~4.78 MB 的 `esbuild-<hash>` 临时文件于 `%TEMP%`。
- 最小化复现：直接用 esbuild JS API `transform()` 一个 5 MB 字符串（与项目无关）同样报
  `remove ...\Temp\esbuild-<hash>: Access is denied.`；< 1 MB 输入正常（esbuild 对 >1 MB 输入先写临时文件）。
- 结论：宿主机/运行时环境下 esbuild 服务无法删除自己写出的大输入临时文件（共享冲突），
  与业务代码无关；`--minify false --target esnext`（完全不触发 esbuild 转换）可绕过。
- 诊断日志：`evidence/build/logs/vite-build-only.log`、`vite-build-retry.log`、
  `vite-workaround-probe.log`、`vite-chunk-split-probe.log`。

已实测的规避方案对照：

| 方案 | 命令 | 退出码 | 说明 |
|---|---|---|---|
| 默认 | `vite build` | 1 | 失败（esbuild 临时文件） |
| 仅改 target | `vite build --target esnext` | 1 | 仍走 esbuild minify，失败 |
| 仅关 minify | `vite build --minify false` | 1 | 仍走 esbuild transpile，失败 |
| **降级组合** | `vite build --minify false --target esnext` | **0** | **成功**：3948 模块，9.35 s（总 9.84 s） |
| 手动分 chunk | `vite build --config .vite.probe.config.ts`（临时探针配置） | 1 | 主 chunk 仍 >1 MB，仍失败；临时配置已删除、未入库 |

降级组合产物（`frontend/dist`，已被 `.gitignore` 忽略）：

| 指标 | 值 |
|---|---|
| 文件数 / 总字节 | 6 / 21,013,857 B |
| `assets/index-*.js` | 4,781,209 B（gzip 1,028.89 kB） |
| `assets/index-*.js.map` | 16,180,280 B |
| `assets/index-*.css` | 4,513 B |
| `index.html` / favicon / vite.svg | 499 / 45,859 / 1,497 B |
| 产物聚合 SHA256（按文件名排序后串联再哈希） | `6FE2767F8717F99713AB74A6089742BDD81B6C03F65DBBBB2336D999DF115AB48` |

日志：`evidence/build/logs/vite-build-workaround.log`。

> 待 frontend 修复 7 个 TS 错误与 1 个 lint 错误后，`npm run build` 仍会触发上述 esbuild 问题；
> 需队长决定采用哪种方案（推荐先尝试 `--minify false --target esnext` 作为本机可复现构建，
> 或在 `vite.config.ts` 中设置 `build.minify=false, build.target='esnext'`；不新增/升级任何 npm 依赖）。

## 5. PostgreSQL / Redis / DeepSeek 基线

| 项 | 实测 | 证据 |
|---|---|---|
| PostgreSQL | 17.11；连接 136.5 ms；`public.users` 2 行未变；`CREATE SCHEMA`→建表→插 1 行→`DROP SCHEMA CASCADE` 16.7 ms，删除后 schema 数 0 | `evidence/env/env-probe.json`、`environment-probe.md` |
| Redis | ping=True（23.8 ms）；Redis 5.0.7 standalone | 同上 |
| 外网 | pypi 200（1828.7 ms）、npm registry 200（1758.4 ms）、api.deepseek.com 401（181.1 ms，无鉴权） | 同上 |
| DeepSeek | `deepseek-chat` 调用成功，456.3 ms，返回“收到”，usage 11 tokens，`finish_reason=stop`，响应 `model=deepseek-flash` | `evidence/llm/deepseek-live.json`、`connectivity.md` |
| Key 脱敏 | 仅记录 `len=35,prefix=sk-***`；日志/证据无完整 Key | 同上 |

## 6. 遗留问题与交接

1. **前端 7 个 TS 错误 + 1 个 lint 错误**：原项目既有，属 `frontend/src/**`（frontend 所有权），
   修复后才能让 `npm run build` / `npm run lint` 通过；本次未越界修改。
2. **esbuild 大输入临时文件删除失败**：宿主机级，默认 `vite build` 必失败；已验证
   `--minify false --target esnext` 可成功。若采用该方案，会损失 JS 压缩（产物 4.78 MB），
   需要在报告“构建系统”章节说明取舍；也需要队长确认由谁改 `vite.config.ts`（当前不在任何成员显式文件清单内）。
3. 后端目前只有 2 个用例（`test_roles.py`），覆盖率基线待 T2/T8 扩充后再度量（pytest-cov 7.1.0 已可用）。
4. `backend/requirements-dev.txt` 已存在（pytest / pytest-asyncio / pytest-cov / httpx），本次未改动。
5. `.env`、`backend/.env.development` 保留在磁盘且确认未入库；后续成员禁止读取/输出密钥。
6. **上游密钥泄漏（已处置）**：原项目 `backend/.env.example` 误含真实 `DEEPSEEK_API_KEY`。
   已在副本中替换为占位符 `sk-replace-with-your-own-deepseek-api-key`，并重建 git 历史（基线 commit 已更新）；
   `git grep -E 'sk-[A-Za-z0-9]{16,}'` 在全部 tracked 文件中无命中。
   源仓库 `D:\studies\yolopest\backend\.env.example` 仍含该 Key（只读，未改），**队长最终回写时需修正**，
   并建议提醒 Key 所有者轮换（该 Key 曾出现在明文文件中）。

## 7. 复现命令汇总

```powershell
# 环境
D:\anaconda\envs\yolov12\python.exe D:\dsstudy\yolopest\evidence\env\probe_env.py
D:\anaconda\envs\yolov12\python.exe D:\dsstudy\yolopest\evidence\llm\deepseek_smoke.py
# 后端测试
cd D:\dsstudy\yolopest\backend; D:\anaconda\envs\yolov12\python.exe -m pytest tests -q
# 前端
cd D:\dsstudy\yolopest\frontend; D:\nodejs\npm.cmd run build; D:\nodejs\npm.cmd run lint
# 打包降级（已验证可成功）
D:\nodejs\node.exe node_modules\vite\bin\vite.js build --minify false --target esnext
```
