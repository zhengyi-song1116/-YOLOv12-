# M3 最终构建与打包证据（2026-11-29）

- 执行成员：build
- 仓库：`D:\dsstudy\yolopest`（HEAD `af0e352`，构建时工作区另含依赖合并变更，见 §5）
- 版本：`VERSION=1.0.0`
- 环境：Windows 10/11 + PowerShell 5.1、Python 3.11.17、Node v22.22.1、npm 10.9.4、vite 6.2.1、terser 5.39.0
- 构建命令（全文统一，未经修改）：
  ```powershell
  cd D:\dsstudy\yolopest
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build.ps1
  ```
- 说明：本机 DSH 终端受执行策略限制，必须用上面带 `-ExecutionPolicy Bypass` 的形式（见 `docs/BUILD.md`）。
- 原始日志：`build-1.log`、`build-2.log`、`build-3-repro.log`（本目录），以及 `logs/build-20261129-*.log`。

## 0. 结论速览

| 项 | 结果 |
|---|---|
| 全流程构建 7 次（2 次连续 + 1 次模拟复现 + 4 次最终态重建/复验） | 全部 **exit 0** |
| 四次阶段耗时（build-1） | clean 0.17 s / compile 26.69 s / test 59.42 s / package 2.85 s，**总 89.18 s** |
| 最终产物 | `dist/yolopest-1.0.0.zip`，**2,260,733 B**，**534 个文件**，SHA256 `8C22BBC5…4C3CC3`（build-7，t14 历史；**报告口径改用 §0.1 的 t15 521 条目**） |
| 两次连续构建一致性 | 压缩包 SHA 不同（仅 `BUILD-INFO.txt` 时间戳/日志路径差异）；**534 个内部文件逐字节一致**（build-6 vs build-7、build-2 vs build-3 均实测） |
| 后端全量测试 | **122 passed, 1 skipped**，56.78 s，exit 0 |
| 覆盖率（pytest-cov） | **69%**（1786/2592 行，42 个文件） |
| 前端 | `npm run build` exit 0 / 24.47 s；`npm run lint` exit 0 / 2.81 s（0 error 0 warning） |
| 依赖升级合并 | axios 1.8.2→1.21.1、form-data 4.0.2→4.0.6；audit critical 25→22（**critical 0**）；build/lint 通过；**已合并（工作区待统一提交）** |
| CI | 无 GitHub 远端未触发，已做本地等价验证（npm ci --dry-run / pytest / build / lint） |
| 只读校验 verify.ps1 | 初次 41/42（发现外部证据文件泄漏真实 Key）→ 经队长授权工作区脱敏 → **最终 42/42 通过**（见 §8） |

## 0.1 t15 验收后补正（报告口径以此为准）

t15 验收发现 t14 build-7 的 zip 含 13 张测试生成的处置照片（`backend/app/static/disposal/<uuid>/*.jpg`），
`build.ps1` 的 package 排除列表当时未覆盖该运行期目录。补正如下（时间 2026-11-29 18:39–18:52）：

| 产物/口径 | 条目数 | 字节 | SHA256 | 说明 |
|---|---|---|---|---|
| t14 build-7（历史） | 534 | 2,260,733 | `8C22BBC5…4C3CC3` | 含 13 张测试处置照片 + `backend/.coverage` |
| **t15 干净重建（报告口径）** | **521** | **2,256,994** | **`2BE62535629511723AB057AC1B330596439B0FC3762BCE4A7DF0530BAAFC2106`** | 已删除 13 张照片；仍含 `backend/.coverage`（测试覆盖率库）；与 t14 剔除照片后 521/521 条目名一致，仅 `README.md`、`BUILD-INFO.txt` 不同（[`artifact-compare-t14-vs-t15.json`](artifact-compare-t14-vs-t15.json)） |
| build-8 修复后验证（内部） | 520 | 2,253,857 | `6555D414…0DBEA2` | 使用修复后的 build.ps1；无处置照片、无 `.coverage`；早于 report/out 新增 docx |

**build.ps1 修复**（`scripts/build.ps1` package 排除项）：

- `backend/app/static/disposal/`（前缀排除，处置照片）；
- `backend/.coverage`、`backend/coverage.xml`、`backend/coverage.json`、`.coverage`、`htmlcov/`（覆盖率产物）；
- 验证：在 disposal 下放置探针文件后执行 `build.ps1 -Stage package`，**exit 0、520 条目、探针未进包**
  （`build-run-package-fix.json`、`logs/t18-package-fix.log`）。

**报告/验收口径建议**：

1. 采用 **t15 干净重建：521 条目 / 2,256,994 B / SHA256 `2BE62535…0AFC2106`**（与 `evidence/acceptance/` 一致）；
2. 如追求“连 `.coverage` 也不含”的包，可用 build-8 的 520 条目 / 2,253,857 B，但需注明其早于 report/out 最新 docx；
3. 构建耗时按 t15 的 **87.72 s**（clean 0.15 / compile 27.72 / test 57.39 / package 2.42）或 build-8 的 82.57 s 单独标注，不得与 t14 的 91.68 s/534 条目混用；
4. 后续 `build.ps1` 已排除测试照片与覆盖率产物，重新构建时条目数会随 `report/` 实际文件变化（520–524），以当时 `build-run.json` 为准。

**运行记录说明**：t15 的 `build-run.json` 在后续修复构建中被覆盖；t15 数字以
`evidence/acceptance/build-run-2.log`、`evidence/build/logs/build-20261129-184148.log` 与
`evidence/build/artifacts/yolopest-1.0.0-t15-clean.zip` 为准；当前 `evidence/build/build-run.json`
为修复后的 build-8（520 条目/82.57 s）记录。

## 1. 三次全流程构建（阶段耗时 / 退出码 / 产物）

| 构建 | 开始时间 | clean | compile | test | package | 总耗时（脚本计时） | 墙钟 | 退出码 | zip 字节 | zip SHA256 |
|---|---|---|---|---|---|---|---|---|---|---|
| build-1（干净状态） | 18:07:48 | 0.17 s | 26.69 s | 59.42 s | 2.85 s | **89.18 s** | 89.8 s | **0** | 2,260,171 | `C9977E877F3095948EF1E8C8577A97F56CB53AF51B4B8C2FD8E365C308E1D5D4` |
| build-2（立即第二次） | 18:09:21 | 0.14 s | 22.69 s | 57.81 s | 2.60 s | **83.28 s** | 83.83 s | **0** | 2,260,171 | `F6581256CB29F6DFE1D4883F303F1CEC68DB123519BD6C9C40DA18375191ED35` |
| build-3（模拟复现） | 18:10:52 | 0.03 s | 22.44 s | 56.00 s | 2.59 s | **81.11 s** | 81.59 s | **0** | 2,260,170 | `CE85401F0C21B6708A5C404F77650830739EA2978A99EC39279A2AB214EA14A0` |

- 阶段耗时来源：`build-run-1.json` … `build-run-5.json`（build.ps1 输出的机器可读报告）。
- build-1 为冷启动（含 `tsc -b` 全量编译、pytest 首次导入）；build-2 起 TypeScript 增量与 Python 字节码缓存命中，compile/test 各快约 2–4 s。
- 三次均从 clean 阶段开始：删除 `dist/`、`frontend/dist/`、`backend/**/__pycache__`（35 个）。

### 1.1 最终产物重建（build-6 / build-7）

`docs/BUILD.md` 的 M3 章节会进入 zip；为避免“产物内文档描述自身哈希”的自指问题，该章节只写结论、
具体数字留在 evidence（不进入 zip），并以此最终内容重建两次：

| 构建 | 开始时间 | clean | compile | test | package | 总耗时 | 退出码 | zip 字节 | zip SHA256 |
|---|---|---|---|---|---|---|---|---|---|
| build-6 | 18:23:13 | 0.16 s | 26.09 s | 60.76 s | 2.74 s | **89.80 s** | **0** | 2,260,734 | `ED6CEEAC566559C6DE214C1B882A5DF4C2404A668B2A959A00F5B10E1A67916A` |
| build-7（最终） | 18:24:46 | 0.15 s | 26.27 s | 62.49 s | 2.72 s | **91.68 s** | **0** | 2,260,733 | `8C22BBC53431F433E11DD7C5302A42B9D15A86301D1FA70201CE773F1D4C3CC3` |

- build-6 / build-7 内部文件比较（`artifact-compare.json`）：534/534 条目名相同，533 个文件 SHA256 一致，唯一差异 `BUILD-INFO.txt`。
- 此前 build-4/5 为中间产物（BUILD.md 仍含自指哈希），已被 build-6/7 取代；其对比保留在 `artifact-compare-build4-5.json` 供追溯。
- 最终 `dist/yolopest-1.0.0.zip` 为 build-7 产物；build-1~3 保留为“两次构建 + 复现”的对照证据。

## 2. 最终产物

```
dist/yolopest-1.0.0.zip        ← build-7（最终交付）
size = 2,260,733 B (2.16 MiB)
sha256 = 8C22BBC53431F433E11DD7C5302A42B9D15A86301D1FA70201CE773F1D4C3CC3
entries = 534（含 BUILD-INFO.txt）
```

> build-6 产物为 2,260,734 B / `ED6CEEAC…67916A`；build-1~3 产物见 §1（build-3 为 2,260,170 B / `CE85401F…EA14A0`）。

### 2.1 内容清单（顶层统计，完整清单见 `zip-contents.txt`）

| 顶层 | 条目数 |
|---|---|
| backend | 339 |
| frontend | 154（含 `frontend/dist/` 5 个构建产物） |
| report | 14 |
| docs | 10 |
| scripts | 3 |
| .github | 3 |
| 根文件（README/CHANGELOG/LICENSE/VERSION/docker-compose/.env.example/.gitignore/.vscode 等） | 7 |
| BUILD-INFO.txt | 1 |

### 2.2 关键内部文件

| 文件 | 字节 | SHA256（前 16） |
|---|---|---|
| `frontend/dist/assets/index-CMxaFW54.js` | 2,120,613 | `3884373720207a0b…` |
| `frontend/dist/assets/index-DY4VYkuV.css` | 2,673 | `088991a5e84b8b8a…` |
| `frontend/dist/index.html` | 499 | `b149656d21834c36…` |
| `docs/BUILD.md` | 7,649 | `e2da200b63ef8953…` |
| `scripts/verify.ps1` | 7,288 | `8412436dbfad34eb…` |
| `VERSION` | 6 | `59854984853104df…` |
| `BUILD-INFO.txt` | 184 | 含构建时间戳（每次不同） |

### 2.3 排除项核验（全部 PASS）

| 排除项 | 结果 |
|---|---|
| `node_modules/` | 不在包内 ✅ |
| `evidence/` | 不在包内 ✅ |
| `backend/model_weights/` | 不在包内 ✅ |
| `.git/` | 不在包内 ✅ |
| `.env` | 不在包内 ✅ |
| `backend/.env.development` | 不在包内 ✅ |
| `frontend/dist/` | 在包内（构建产物）✅ |

机器可读核验：`evidence/build/artifact-compare.json` 的 `exclusion_checks` 全为 true。

## 3. 两次构建一致性分析

| 对比项 | build-1 vs build-2 | build-2 vs build-3（逐条目） | build-6 vs build-7（逐条目，最终态） |
|---|---|---|---|
| zip SHA256 | 不同 | 不同 | 不同 |
| zip 字节数 | 相同（2,260,171） | 相差 1 B（2,260,171 vs 2,260,170） | 相差 1 B（2,260,734 vs 2,260,733） |
| 内部文件 | 未保留 build-1 zip；三次构建的 JS 资产文件名均为 `index-CMxaFW54.js`（内容哈希命名），可判定一致 | **534/534 条目名相同，533 个文件 SHA256 完全一致** | **534/534 条目名相同，533 个文件 SHA256 完全一致** |
| 唯一差异 | `BUILD-INFO.txt` 的 `built_at` 与 `log` 字段（时间戳/日志文件名） | 同左（实测 `differing_entries=["BUILD-INFO.txt"]`） | 同左（`artifact-compare.json`） |

差异原因（如实说明，不伪造一致）：

1. `scripts/build.ps1` 会在包内写入 `BUILD-INFO.txt`，内容包含 `built_at`（精确到 100ns）和本次构建日志路径；
   两次构建必然不同，进而导致 zip 内该条目 CRC/大小变化，压缩包整体 SHA 必然不同。
2. zip 条目元数据（文件 mtime）随构建时间变化，也会影响压缩字节流。
3. 结论：**源码与构建产物内容可复现**（除元数据清单外逐字节一致）；**压缩包字节级不可复现**是本脚本的设计选择（便于溯源），不是构建不稳定。
4. 若需字节级可复现包，可去掉 `BUILD-INFO.txt` 或固定 `SOURCE_DATE_EPOCH` 风格时间戳；本期保持可追溯优先，未改脚本。
5. 最终态（build-6/7）在 verify 工具加固与 BUILD.md 定稿后重建，二者都进入 zip（`docs/BUILD.md`、`scripts/verify.ps1` 哈希见 §2.2）；因此最终包哈希与 build-1~5 不同，但 build-6/7 之间仍满足“仅 BUILD-INFO 差异”。

## 4. 模拟“他人复现”（build-3）

| 步骤 | 命令/动作 | 结果 |
|---|---|---|
| 1. 清空构建产物 | 删除 `dist/`、`frontend/dist/`、`backend/**/__pycache__`（35 个） | `dist_exists=False`、`frontend_dist_exists=False` |
| 2. 按 README 命令重建 | README §6“验证（与 CI 等价）”与“一键构建”给出 `.\scripts\build.ps1`；本机用 `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build.ps1` | exit 0，81.11 s，产物 2,260,170 B |
| 3. 与 build-2 比较 | 534 条目逐项 SHA256 | 仅 `BUILD-INFO.txt` 不同，其余 533 个文件一致 |

- 复现只依赖仓库源码 + 已安装依赖（`node_modules` 保留；不重新联网安装）。
- 未做“全新机器 `npm ci`”复现（会重装 200 MB 依赖，且与 M2 演练重复）；lockfile 一致性用 `npm ci --dry-run` 验证（exit 0，1.16 s）。
- build-3 复现的是 build-1/2 时点源码；随后 verify 工具加固与 BUILD.md 定稿，最终态用 build-6/7 再次验证（同源码连续两次，内部文件仅 BUILD-INFO 不同）。

## 5. 依赖升级合并（axios 1.21.1）

按任务要求复现并合并 M2 的 Dependabot 演练结果（F1 已完成）：

| 步骤 | 命令 | 退出码 | 耗时 | 结果 |
|---|---|---|---|---|
| 安装 | `cd frontend; npm install axios@1.21.1 --save` | **0** | 3.38 s | 新增/变更 7 个包；axios 1.21.1、form-data 4.0.6 |
| 差异 | `git diff --stat` | — | — | `package-lock.json` +52/−22（72 行），`package.json` 1 行 |
| 审计 | `npm audit --registry=https://registry.npmjs.org --json` | **1**（仍有漏洞） | — | **22 个**：0 critical / 15 high / 4 moderate / 3 low（合并前 25：1/16/5/3）；axios 与 form-data 已消除 |
| 审计（critical 门禁） | `npm audit --registry=https://registry.npmjs.org --audit-level=critical` | **0** | 11.43 s | 无 critical；剩余 22 个均为既有（3 low/4 moderate/15 high），不阻塞合并 |
| 构建 | `npm run build` | **0** | 22.38 s | 3972 模块；JS 2,120.61 kB / gzip 624.84 kB（vite 17.48 s） |
| 静态检查 | `npm run lint` | **0** | 3.41 s | 0 error 0 warning |

- **判定：已合并**（保留工作区对 `frontend/package.json`、`frontend/package-lock.json` 的变更，等待队长统一提交；未强制升级其他包）。
- audit 退出码为 1 属预期：剩余 22 个漏洞均为合并前既有（react-router-dom/vite/uuid/eslint 等），不属于本次升级引入；
  验收标准为“目标 critical/high 消除 + critical=0 + build/lint 通过”，三项均满足。
- 证据：`logs/m3-merge-install.log`、`merge-audit-after.json`、`logs/m3-merge-audit-critical.log`、`logs/m3-merge-build.log`、`logs/m3-merge-lint.log`。

## 6. 全量测试与覆盖率

| 项 | 命令 | 退出码 | 耗时 | 结果 |
|---|---|---|---|---|
| 后端全量测试（build.ps1 内） | `cd backend; python -m pytest tests -q` | 0 | 56.00–63.21 s（7 次） | 每次均 122 passed, 1 skipped（无失败） |
| 后端全量测试（复核计数） | `python -m pytest tests -o addopts="" -q` | 0 | 56.78 s | **122 passed, 1 skipped, 16 warnings** |
| 覆盖率 | `python -m pytest tests -q --cov=app --cov-report=term-missing --cov-report=json/xml` | 0 | 66.37 s | **69%**（1786/2592 行，42 文件） |
| 前端构建 | `cd frontend; npm run build` | 0 | 24.47 s | 3972 模块，JS 2,120.61 kB |
| 前端静态检查 | `npm run lint` | 0 | 2.81 s | 0 error 0 warning |

覆盖率要点（完整见 `coverage-final.json`）：domain 模块风险 93%、建议 97%、知识库 87%、工单 94%；
api/risk 78%、api/work_orders 48%、llm_advisor 80%、video_pipeline 77%、video 49%。
测试数从 t13 记录的 120 增至 122，是 B3/B4 后续补充回归用例所致；README 第 130 行仍写 120（**文档轻微滞后，建议 docs 同步**）。

## 7. CI 本地等价验证（无 GitHub 远端，未实际触发）

| CI 步骤 | 本地等价命令 | 退出码 | 结果 |
|---|---|---|---|
| 前端依赖锁定 | `cd frontend; npm ci --dry-run --ignore-scripts` | **0** | 1.16 s，lockfile 与 package.json 一致 |
| 后端测试+覆盖率 | `cd backend; pytest tests --cov=app ...` | **0** | 122 passed/1 skipped，69% |
| 前端构建 | `npm run build` | **0** | 24.47 s |
| 前端 lint | `npm run lint` | **0** | 2.81 s |

`.github/workflows/ci.yml` 中后端 job 还包含 PostgreSQL 17 service；本次本地未单独启动容器（测试直连本机 PostgreSQL 17.11，独立 schema），已由 pytest 全绿覆盖。

## 8. 安全事件处置（verify 初次失败 → 脱敏 → 42/42）

`scripts/verify.ps1` 初次运行 **41/42 通过，1 项失败**：

- 失败项：`已跟踪文件无真实 DeepSeek Key`
- 命中文件：`evidence/test/logs/pytest-full-root.log`（**已入库**，提交 `f83ce45`）第 79、128 行，
  pytest 报错回显了真实 Key（当前有效，与根 `.env` 一致）。
- 时间线：
  1. **18:17** 初次 verify → 41/42，失败详情中的 Key 已由工具即时掩码（`sk-***REDACTED***`）；日志 `logs/m3-verify.log`；
  2. **18:17** 向队长上报；队长授权**仅工作区脱敏、不重写历史**（历史清理由后续 t18 统一执行）；
  3. **18:17–18:18** 执行 `evidence/build/sanitize_logs.py`：`evidence/test/logs/pytest-full-root.log` 替换 2 处、
     `evidence/build/logs/m3-verify.log` 替换 4 处；同目录其他日志与 evidence 全量扫描 0 命中 → 真实 Key 残留 **0**；
  4. **18:18:34** 复跑 `scripts/verify.ps1` → **42/42 通过，exit 0**；**18:27** 在全部构建完成后再次复跑，仍 **42/42**（日志 `logs/m3-verify-final.log`）。
- 工具加固：`scripts/verify.ps1` 的密钥扫描输出现在会自动把 `sk-` 长串替换为 `sk-***REDACTED***`，
  避免校验日志二次泄漏。
- 遗留：git 历史 `f83ce45` 仍含该真实 Key，**需立即轮换 Key**，并由 t18 用 `git filter-repo` 清理后同步提交号；
  本次未改写历史、未修改 `.env`。
- 影响：不影响 M3 构建产物（zip 已排除 `evidence/`，包内无该文件）。

## 9. 其他已知限制

1. 压缩包字节级不可复现（仅 `BUILD-INFO.txt` 时间戳/日志路径差异），内部文件逐字节可复现。
2. 构建耗时包含真实 pytest（约 56–63 s），受机器负载影响 ±5 s；**七次构建全部成功**。
3. 主 JS chunk 2.12 MB，vite 提示 >500 kB（antd+recharts 单入口），非失败；未做 code-splitting。
4. 本机执行策略限制须用 `powershell -NoProfile -ExecutionPolicy Bypass -File`。
5. CI 未在 GitHub Runner 实际运行（无远端），仅本地等价验证。
6. 依赖合并与 M3 证据仍在工作区，未执行 git 提交（等待队长统一提交）。
7. 最终产物为 build-7；build-1~3 为“两次构建+复现”对照，build-6/7 为最终态连续构建。

## 10. 证据文件

| 文件 | 内容 |
|---|---|
| `build-1.log` / `build-2.log` / `build-3-repro.log` / `build-4-final.log` / `build-5-final.log` | 前序构建（两次连续 + 复现 + 中间重建）控制台输出 |
| `build-6-final.log` / `build-7-final.log` | 最终态两次连续构建（最终产物 build-7） |
| `build-run-1.json` … `build-run-7.json` | 七次构建机器可读报告 |
| `artifacts/yolopest-1.0.0-build{2,3-repro,4,5,6,7}.zip` | 构建产物副本（用于逐文件比较） |
| `artifact-compare.json` | **最终态**（build-6 vs build-7）内部文件哈希对比与排除项核验 |
| `artifact-compare-build4-5.json` / `artifact-compare-build2-3.json` | 中间构建与前序构建的对比结果（追溯用） |
| `zip-contents.txt` | 最终产物（build-7）534 条目完整清单（名称/大小/SHA256） |
| `coverage-final.json` / `coverage-final.xml` | 全量测试覆盖率 |
| `merge-audit-after.json` | 依赖合并后 npm audit |
| `sanitize_logs.py` | 密钥脱敏脚本（仅证据用，读取 `.env` 不输出） |
| `logs/m3-*.log` | 合并、测试、前端、npm ci、verify（初查/复查）等原始日志 |
| `reproducibility.md` | 可复现性方法与分析 |
