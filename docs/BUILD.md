# YoloPest 构建手册（BUILD）

> 适用版本：`VERSION=1.0.0`；维护者：build 成员。
> 本文与 `docs/ENVIRONMENT.md`、`evidence/build/build-script.md`、`evidence/build/comparison.md` 配套。
> 实测环境：Windows 10/11 + PowerShell 5.1 + Python 3.11.17 + Node v22.22.1 + npm 10.9.4。

## 1. 一条命令构建

```powershell
cd D:\dsstudy\yolopest
.\scripts\build.ps1
```

> 若所在终端执行策略受限（本机 DSH 会话直接调用会报 `PSSecurityException: AuthorizationManager 检查失败`），
> 改用：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1`。

等价于依次执行 **clean → compile → test → package**：

| 阶段 | 动作 | 失败时行为 |
|---|---|---|
| `clean` | 删除仓库根 `dist/`、`frontend/dist/`、`backend/**/__pycache__` | 立即中止，退出码 1 |
| `compile` | `python -m compileall`（app/tests/main/create_tables/scripts）+ `npm run build`（`tsc -b && vite build`） | 立即中止，退出码 1，提示 TS 错误或已知问题 |
| `test` | `python -m pytest tests -q`（cwd=`backend`） | 立即中止，退出码 1，打印失败摘要 |
| `package` | 生成 `dist/yolopest-1.0.0.zip`，记录文件数/大小/SHA256 | 立即中止，退出码 1 |

脚本行为：

- 每阶段打印开始/结束与耗时；总耗时写入 `evidence/build/build-run.json`，完整日志写入
  `evidence/build/logs/build-<时间戳>.log`。
- 任一阶段失败都会输出 `[FAIL] 阶段 'xxx' 失败：…` 与日志路径，非 0 退出。
- Python 解释器优先取环境变量 `YOLOPEST_PYTHON`，否则默认 `D:\anaconda\envs\yolov12\python.exe`；
  npm 优先 `YOLOPEST_NPM`，否则默认 `D:\nodejs\npm.cmd`。
- 只做诊断时可指定单阶段：`.\scripts\build.ps1 -Stage test`；**最终交付构建必须不带 `-Stage`**。

## 2. 构建产物

`dist/yolopest-1.0.0.zip`（版本号来自 `VERSION`，写入文件名）：

- **包含**：`backend/`（源码、tests、requirements；不含模型权重）、`frontend/`（源码 + `dist/` 构建产物；
  不含 `node_modules`）、`docs/`、`scripts/`、`report/`、`.github/`、根目录说明文件。
- **排除**：`.git/`、`node_modules/`、`.venv/`、`.conda/`、`__pycache__/`、`backend/model_weights/`、
  `evidence/`（大文件）、`.pytest_cache/`、`*.pyc`、根 `dist/` 自身；
  以及运行期/测试产物：`backend/app/static/disposal/`（处置照片）、`backend/.coverage`、
  `backend/coverage.xml`、`backend/coverage.json`、`htmlcov/`。
- **安全**：显式排除 `.env` 与 `backend/.env.development`（含真实密钥），压缩包内不含任何密钥。
- 压缩包内附 `BUILD-INFO.txt`：版本、构建时间、构建脚本、日志路径。

## 3. 只读校验

```powershell
.\scripts\verify.ps1
```

检查项（全部只读，不写文件）：

1. `VERSION` 存在且符合 `X.Y.Z`；
2. 关键文件齐全（requirements、pytest.ini、package-lock、契约、BUILD/ENVIRONMENT、CI、dependabot 等）；
3. Python 可执行且 ≥3.11，关键依赖可导入；Node/npm 可执行；`node_modules` 存在；
4. `.env`、`backend/.env.development` 被忽略且未被跟踪；已跟踪文件无真实 `sk-` Key；无 >5MB 跟踪文件；
5. `docs/DESIGN_CONTRACT.md` 含 single source of truth 声明，且与 `D:\dsstudy\plans\DESIGN_CONTRACT.md` 哈希一致；
6. `evidence/*`、`report/` 目录结构完整。

全部通过退出 0，否则退出 1 并列出失败项。

## 4. CI（GitHub Actions）

`.github/workflows/ci.yml`：

- **backend**：Ubuntu + Python 3.11 + PostgreSQL 17 service；先装 CPU 版 torch，再 `pip install -r backend/requirements*.txt`；
  `pytest --cov=app --cov-report=term-missing --cov-report=xml:coverage.xml`，覆盖率文件作为 artifact 上传。
- **frontend**：Ubuntu + Node 22 + npm 缓存；`npm ci` → `npm run build` → `npm run lint`。

本地等价命令：

```powershell
# backend
cd backend
D:\anaconda\envs\yolov12\python.exe -m pytest tests -q --cov=app --cov-report=term-missing
# frontend
cd ..\frontend
npm ci; npm run build; npm run lint
```

> 注意：`frontend/.npmrc` 指向 npmmirror，`package-lock.json` 的 `resolved` 也是 npmmirror 地址；
> GitHub Runner 可访问但可能较慢，必要时在 CI 中显式 `npm config set registry https://registry.npmjs.org` 并重建 lockfile（需评审）。
>
> 本期工作区无 GitHub 远端，`ci.yml` 未在 GitHub Runner 实际触发；已按 job 中的同一组命令在本地完成等价验证
> （`npm ci --dry-run`、`npm run build`、`npm run lint`、`pytest --cov`），证据见 `evidence/deps/dependabot-pr.md`
> 与 `evidence/build/logs/`。

## 5. 依赖治理

- **Dependabot**（`.github/dependabot.yml`）：npm（`/frontend`）与 pip（`/backend`）每周一检查；
  PR 上限 5；patch 更新合并为一个 PR；忽略 semver-major。
- **漏洞扫描**：
  ```powershell
  cd frontend
  npm audit --registry=https://registry.npmjs.org --json > ..\evidence\deps\npm-audit.json
  cd ..\backend
  D:\anaconda\envs\yolov12\python.exe -m pip_audit -r requirements.txt -f json -o ..\evidence\deps\pip-audit.json
  ```
  说明：`pip_audit` 读取含中文注释的 requirements 时需 `PYTHONUTF8=1`（否则 GBK 解码失败）。
- 依赖树、许可证、重复版本分析见 `evidence/deps/vuln-report.md`。
- 自动升级演练见 `evidence/deps/dependabot-pr.md`（独立克隆 `D:\dsstudy\_dependabot_pr`）。

## 6. 已知问题与处理

| 问题 | 现象 | 处理 |
|---|---|---|
| 前端既有类型错误（F1 修复） | 基线 `npm run build` 报 7 个 TS 错误（`../../types` 路径、隐式 any、`useVideoUpload` 的 `results`） | 由 frontend 在 F1 修复；build.ps1 保持标准 `npm run build`，不绕过 |
| esbuild 大输入临时文件 | 宿主机上 `vite build` 报 `remove ...\Temp\esbuild-<hash>: Access is denied`（esbuild 0.25.1，>1MB 输入） | 由 frontend 在 `vite.config.ts` 设 `target:'esnext'` + `minify:'terser'` + `sourcemap:false`；诊断时可用 `vite build --minify false --target esnext`，**不得作为最终构建证据** |
| 基线 lint 错误 | `AuditLogs.tsx:6:38` 使用 `any` | 由 frontend 在 F1 修复 |
| torch 下载体积大 | CI 安装 CUDA 版 torch 约数 GB | CI 先装 CPU 版：`--index-url https://download.pytorch.org/whl/cpu` |

## 7. 证据路径

- 构建脚本实测（阶段退出码、耗时、包内容）：`evidence/build/build-script.md`
- 构建运行记录：`evidence/build/build-run.json`、`evidence/build/logs/build-*.log`
- 构建系统比较（npm vs pnpm）：`evidence/build/comparison.md`
- 环境事实：`docs/ENVIRONMENT.md`、`evidence/env/env-probe.json`

## 8. M3 最终构建实测（2026-11-29）

> 具体数字（各阶段耗时、产物哈希、逐文件一致性）以 `evidence/build/final-build.md` 与
> `evidence/build/reproducibility.md` 为准；本节只记录结论。

| 项 | 结果 |
|---|---|
| 全流程构建 | 多次（两次连续 + 一次模拟复现 + 最终态连续两次），全部 exit 0 |
| 单次总耗时 | 约 81–94 s（clean/compile/test/package 四阶段） |
| 最终产物 | `dist/yolopest-1.0.0.zip`，520–524 条目（取决于 `report/` 实际文件；测试处置照片与覆盖率产物已排除），约 2.15–2.6 MiB（报告口径见 `evidence/build/final-build.md` §0.1） |
| 两次一致性 | 同源码两次构建 533/534 内部文件逐字节一致；仅 `BUILD-INFO.txt` 时间戳/日志路径不同（zip SHA 因此不同） |
| 后端测试 | 122 passed / 1 skipped；覆盖率 69% |
| 前端 | build exit 0、lint exit 0 |
| 依赖合并 | axios 1.21.1 + form-data 4.0.6（audit 22，critical 0） |
| 安全处置 | verify 初查发现外部证据文件泄漏 Key → 工作区脱敏 → verify 42/42 |
| 详细证据 | `evidence/build/final-build.md`、`evidence/build/reproducibility.md`、`build-*.log` |
