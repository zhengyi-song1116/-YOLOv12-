# 构建脚本证据（M2）

- 执行成员：build
- 脚本：`scripts/build.ps1`（构建）、`scripts/verify.ps1`（只读校验）、`VERSION`（1.0.0）
- 运行环境：Windows + PowerShell 5.1、Python 3.11.17、Node v22.22.1、npm 10.9.4
- 说明：**M2 只做分阶段验证，未运行最终完整构建**（按任务要求由 M3 执行 `build.ps1` 全流程并留最终证据）。

## 1. 调用方式与执行策略

本机 DSH 会话中直接 `& .\scripts\build.ps1` 会报 `PSSecurityException: AuthorizationManager 检查失败`；
改用显式绕过执行策略即可正常运行（脚本本身无签名要求）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1
# 诊断单阶段
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 -Stage test
```

`docs/BUILD.md` 已补充该说明。

## 2. 阶段验证结果（分阶段执行，非最终构建）

| 时间 | 阶段 | 命令 | 退出码 | 耗时 | 结果 |
|---|---|---|---|---|---|
| 17:08:58 | clean | `-Stage clean` | **0** | 0.13 s | 删除 `frontend/dist`、`backend/**/__pycache__`（31 个）；`dist/` 不存在跳过 |
| 17:09:02 | test | `-Stage test` | **0** | 2.04 s | `pytest tests -q` 通过（当时 2 个用例；M3 将跑全量） |
| 17:09:13 | compile（前端修复前） | `-Stage compile` | **1** | 4.91 s | 按设计**立即失败**：`npm run build` 报 frontend 既有/在修 TS 错误，输出可读 `[FAIL] 阶段 'compile' 失败…` |
| 17:09:38 | compile（前端修复后） | `-Stage compile` | **0** | 25.06 s | compileall + `npm run build` 通过：3963 模块，vite 内部 19.50 s，产物 2.09 MB JS（gzip 616.32 kB） |
| 17:10:29 | package | `-Stage package` | **0** | 2.59 s | `dist/yolopest-1.0.0.zip`：496 源文件 + BUILD-INFO，2.1 MB，SHA256 `4AF5E1CEB46F5077E46A99DA591B20E0E9F1432F07A08BFA75D24F7A78ECD36E` |
| 17:11:00 | 失败路径 | `-Stage test -PythonPath C:\no-such-python.exe` | **1** | 0.03 s | 可读错误“可执行文件不存在”，报告 `failedStage=test`、阶段状态 failed |

### 2.1 包内容与排除项核验（package 阶段产物）

zip 共 **497** 个条目：

| 检查项 | 结果 |
|---|---|
| `node_modules/` | 不存在 ✅ |
| `evidence/` | 不存在 ✅ |
| `backend/model_weights/` | 不存在 ✅ |
| `.git/` | 不存在 ✅ |
| `.env` / `backend/.env.development` | 不存在 ✅ |
| `frontend/dist/` | **包含** ✅ |
| `BUILD-INFO.txt` | 包含 ✅ |
| 顶层目录 | `.github, backend, docs, frontend, report, scripts, VERSION, README.md …` |

### 2.2 构建报告（`evidence/build/build-run-*.json`）

- `build-run-clean.json`：status=passed，clean 0.13 s。
- `build-run-test.json`：status=passed，test 2.04 s。
- `build-run-compile.json`：最终 status=passed，compile 25.06 s（首次失败版本已被覆盖为成功版，失败过程见日志 `logs/build-20261129-170913.log`）。
- `build-run-package.json`：status=passed，artifact 2153145 B / 497 files / SHA256 见上。
- `build-run-failfast.json`：status=failed，failedStage=test，用于验证失败即停。

## 3. 开发过程中发现并修复的脚本缺陷（可复核）

| # | 问题 | 现象 | 修复 |
|---|---|---|---|
| 1 | `System.IO.Compression.ZipArchiveMode` 类型找不到 | package 首次执行失败 | 同时 `Add-Type -AssemblyName System.IO.Compression` 与 `.FileSystem` |
| 2 | `evidence/` 被打进 zip | 首次包内出现 evidence | 排除目录名列表加入 `evidence` |
| 3 | 压缩包尝试写入正在被 Tee 占用的日志 | package 失败（文件占用） | 显式跳过 `$LogFile` 自身 |
| 4 | 失败阶段名记录成 step 名（如 `pytest`） | 报告 `failedStage=pytest` | 统一用 `$script:CurrentStage`；失败时补记 stage 记录 |
| 5 | 原生 stderr 触发 NativeCommandError 噪声 | 日志出现红色错误块 | 调用原生命令时临时 `$ErrorActionPreference='SilentlyContinue'`，`*>` 捕获输出 |

## 4. 只读校验（verify.ps1）

```
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1
→ 42 项通过，0 项失败，退出码 0
```

覆盖：VERSION 语义、14 个关键文件、Python/Node/npm 工具链与依赖导入、`node_modules` 与 `npm ls --depth=0`、
`.env`/`backend/.env.development` 忽略与未跟踪、`sk-` 密钥扫描、>5MB 跟踪文件、契约与 plans 哈希一致、
13 个 evidence 子目录 + report。

## 5. 未执行项与交接

- **未执行** `build.ps1`（无参数，clean→compile→test→package 全流程）：按任务要求留给 M3 最终构建，
   M3 需产出两次完整构建记录与产物校验值。
- 本次 compile 成功依赖 frontend 尚未提交的 F1 修复（vite 配置、TS 错误修复）；M3 须在全部任务合入后重跑。
- 当前 `backend/tests` 测试数量会随 T2/T8 增长，M3 的测试耗时以当时为准。

## 6. 日志与证据

| 文件 | 内容 |
|---|---|
| `evidence/build/build-run-*.json` | 各阶段机器可读报告（含耗时、artifact、失败阶段） |
| `evidence/build/logs/build-*.log` | build.ps1 每次运行的完整日志 |
| `evidence/build/logs/m2-stage-*.log` | 分阶段执行的终端输出（含退出码/耗时） |
| `evidence/build/logs/m2-verify.log` | verify.ps1 的 42 项输出 |
| `evidence/build/logs/m2-failfast.log` | 失败路径验证 |
| `dist/yolopest-1.0.0.zip` | 机制验证产物（被 `.gitignore` 忽略，M3 clean 会重建） |
