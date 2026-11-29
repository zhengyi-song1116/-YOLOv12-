# 构建可复现性报告（M3）

- 执行成员：build
- 时间：2026-11-29 18:07–18:13（Asia/Shanghai）
- 仓库：`D:\dsstudy\yolopest`（HEAD `af0e352`，工作区含 axios 合并变更）
- 关联证据：`final-build.md`、`build-1.log`、`build-2.log`、`build-3-repro.log`、`artifact-compare.json`

> **M3 后补正（t15 验收）**：报告口径采用 t15 干净重建 **521 条目 / 2,256,994 B / SHA256 `2BE62535…0AFC2106`**
>（已剔除 13 张测试处置照片；仍含 `backend/.coverage`）。`scripts/build.ps1` 现已排除处置照片与覆盖率产物，
> 修复后 build-8 验证为 520 条目 / 2,253,857 B。详见 `final-build.md` §0.1 与
> `artifact-compare-t14-vs-t15.json`；本报告 §2–§4 的 534 条目对比为 t14 历史证据。

## 1. 可复现性定义与验证方法

本报告区分三个层次：

| 层次 | 定义 | 验证方法 | 结果 |
|---|---|---|---|
| L1 流程可复现 | 同一命令从干净状态可重复跑通 | 连续两次全流程构建 + 一次清空产物后的模拟复现 | **通过**（3/3 exit 0） |
| L2 内容可复现 | 产物内部文件逐字节一致 | 解包比较 534 个条目的 SHA256 | **通过**（533/534 一致，唯一差异为构建清单） |
| L3 字节可复现 | 压缩包 SHA256 完全一致 | 比较 zip SHA256 | **不通过（设计使然）**：`BUILD-INFO.txt` 写入构建时间/日志路径 |

## 2. 实测结果

| 构建 | 场景 | 墙钟 | 脚本计时 | zip 字节 | zip SHA256 |
|---|---|---|---|---|---|
| build-1 | 干净状态，第一次 | 89.8 s | 89.18 s | 2,260,171 | `C9977E877F3095948EF1E8C8577A97F56CB53AF51B4B8C2FD8E365C308E1D5D4` |
| build-2 | 紧接着第二次 | 83.83 s | 83.28 s | 2,260,171 | `F6581256CB29F6DFE1D4883F303F1CEC68DB123519BD6C9C40DA18375191ED35` |
| build-3 | 清空 `dist/`+`__pycache__` 后模拟他人复现 | 81.59 s | 81.11 s | 2,260,170 | `CE85401F0C21B6708A5C404F77650830739EA2978A99EC39279A2AB214EA14A0` |
| build-4 | 中间重建（BUILD.md 自指哈希问题修复前） | 90.62 s | 90.02 s | 2,260,680 | `18003A3180BDE16FEF21B5FD3695C5B4941F0FD57D472DF02BC2802B3D156626` |
| build-5 | 中间重建（同上） | 93.87 s | 93.27 s | 2,260,681 | `EADD5EE4A6687D6961231A355682947BE85280BAAF2CF53CF59944025A996630` |
| build-6 | 最终态（BUILD.md 只写结论、不自指）第 1 次 | 90.40 s | 89.80 s | 2,260,734 | `ED6CEEAC566559C6DE214C1B882A5DF4C2404A668B2A959A00F5B10E1A67916A` |
| build-7 | 最终态第 2 次（**最终交付产物**） | 92.30 s | 91.68 s | 2,260,733 | `8C22BBC53431F433E11DD7C5302A42B9D15A86301D1FA70201CE773F1D4C3CC3` |

阶段耗时（秒）：

| 构建 | clean | compile | test | package | 总计 |
|---|---|---|---|---|---|
| build-1 | 0.17 | 26.69 | 59.42 | 2.85 | 89.18 |
| build-2 | 0.14 | 22.69 | 57.81 | 2.60 | 83.28 |
| build-3 | 0.03 | 22.44 | 56.00 | 2.59 | 81.11 |
| build-4 | 0.16 | 26.21 | 60.81 | 2.79 | 90.02 |
| build-5 | 0.16 | 27.06 | 63.21 | 2.78 | 93.27 |
| build-6 | 0.16 | 26.09 | 60.76 | 2.74 | 89.80 |
| build-7 | 0.15 | 26.27 | 62.49 | 2.72 | 91.68 |

差异解释：build-1 为冷启动（TypeScript 项目引用全量编译、pytest 首次导入 torch/pandas 等），
build-2/3 命中增量缓存，compile/test 合计快约 6 s；build-4/5 为中间重建；build-6/7 在源码最终态
（BUILD.md 只写结论、verify.ps1 加固）后重跑。七次退出码均为 0。

## 3. 产物内容一致性（L2）

`build-2` 与 `build-3`（`artifact-compare-build2-3.json`）以及最终态 `build-6` 与 `build-7`（`artifact-compare.json`）解包比较：

- 条目数：534 / 534；
- 条目名集合完全相同（`only_in_a=[]`、`only_in_b=[]`）；
- **533 个文件 SHA256 完全一致**；
- 唯一差异：`BUILD-INFO.txt`（内容含 `built_at` 与本次日志路径）。

关键内部文件（所有构建的前端 bundle 一致，内容哈希命名）：

| 文件 | 字节 | SHA256（前 16） |
|---|---|---|
| `frontend/dist/assets/index-CMxaFW54.js` | 2,120,613 | `3884373720207a0b…` |
| `frontend/dist/assets/index-DY4VYkuV.css` | 2,673 | `088991a5e84b8b8a…` |
| `frontend/dist/index.html` | 499 | `b149656d21834c36…` |

结论：**源码、前端 bundle、后端代码与文档在同源码的两次构建间完全一致**；差异只来自构建元数据。

## 4. 为什么 zip SHA256 不同（诚实说明）

1. `scripts/build.ps1` 的 package 阶段生成 `BUILD-INFO.txt`：
   ```
   version: 1.0.0
   built_at: 2026-11-29T18:10:42.3694784+08:00
   built_by: scripts/build.ps1
   log: ...\build-20261129-180921.log
   ```
   时间戳与日志名每次不同；
2. zip 条目携带文件 mtime，压缩流随构建时间变化；
3. 因此 zip 整体 SHA 不同，但解包后 533 个业务文件逐字节一致（已实测）。

如果报告要求“两次构建完全相同的 SHA”，可选方案（本期未实施，避免改动已验收的构建脚本）：

- 方案 A：package 不写 `BUILD-INFO.txt`，改用 zip comment（固定文本）；
- 方案 B：固定 `built_at` 为 `SOURCE_DATE_EPOCH` 或 commit 时间，日志路径不入包；
- 方案 C：对解包文件树做规范化哈希（本报告采用的比较方式）。

## 5. 他人复现步骤（已实测）

前置：Windows + PowerShell 5.1、Python 3.11（`D:\anaconda\envs\yolov12\python.exe`）、
Node 22 + npm 10.9.4、仓库根 `.env`（构建不需要 Key；跑测试需要 PostgreSQL 17.11/Redis 可连）。

```powershell
cd D:\dsstudy\yolopest

# 1) 清空构建产物与字节码缓存（模拟新环境）
Remove-Item dist -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item frontend\dist -Recurse -Force -ErrorAction SilentlyContinue
Get-ChildItem backend -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force

# 2) 一键构建（README §6 与 docs/BUILD.md 给出的命令）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build.ps1

# 3) 查看报告与产物
Get-Content evidence\build\build-run.json
Get-FileHash dist\yolopest-1.0.0.zip -Algorithm SHA256
```

预期结果（与 build-7 相同）：

- 退出码 0；clean/compile/test/package 四阶段 passed；
- 总耗时约 80–95 s（机器负载不同会波动；本次 7 次实测 81–94 s）；
- `dist/yolopest-1.0.0.zip` 534 个条目、约 2.16 MiB；
- 解包后 `frontend/dist/assets/index-CMxaFW54.js`（实际文件名以构建输出为准）SHA256 以 `38843737…` 开头；
- 包内 `BUILD-INFO.txt` 的 `built_at` 为本机构建时间（因此 zip SHA 与本文不同属正常）。

## 6. 可复现性边界与限制

| 因素 | 影响 | 缓解 |
|---|---|---|
| `BUILD-INFO.txt` 时间戳 | zip SHA 每次不同 | 按 L2 比较；如需 L3 按 §4 方案改造 |
| node_modules 未重装 | 依赖版本由 lockfile 固定，但未做全新 `npm ci` | `npm ci --dry-run` 验证 lockfile 一致（exit 0, 1.16 s）；M2 演练已在独立克隆做过真实安装 |
| 机器性能/负载 | 阶段耗时 ±5–10 s | 报告记录七次实测区间（81–94 s） |
| Python/Node 版本 | 版本不同可能影响哈希 | 本文固定 3.11.17 / 22.22.1 / npm 10.9.4 |
| 路径硬编码 | 脚本默认 `D:\anaconda\envs\yolov12\python.exe`、`D:\nodejs\npm.cmd` | 可用 `-PythonPath` / `-NpmPath` 或环境变量 `YOLOPEST_PYTHON`/`YOLOPEST_NPM` 覆盖 |
| 测试依赖外部服务 | PostgreSQL/Redis 不可连时 test 阶段失败 | 已有 `.env` 配置；CI 提供 PostgreSQL service |
| 执行策略 | 直接 `.\scripts\build.ps1` 可能被拦截 | 文档统一使用 `-ExecutionPolicy Bypass` |

## 7. 结论

- **流程可复现（L1）**：7 次全流程构建均成功，命令、阶段、产物路径稳定。
- **内容可复现（L2）**：build-2 与 build-3、build-6 与 build-7 的 533 个业务文件均逐字节一致，前端 bundle 内容哈希稳定。
- **字节可复现（L3）**：未达成，原因是包内构建清单含时间戳；最终包为 build-7（`8C22BBC5…4C3CC3`，2,260,733 B），已给出可选的确定性打包方案，供报告“构建可复现性”小节引用。
