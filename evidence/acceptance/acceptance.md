# t15 [Q4] 独立验收报告

- 验收人：qa（独立验证；未参与实现）。
- 时间：2026-11-29 18:32–18:50（Asia/Shanghai）。
- 仓库：`D:\dsstudy\yolopest`，HEAD `8ec13e6b88aa9cd4a0b1e8ec1b040f60a956b3e9`（密钥脱敏后同步提交号）。
- 环境：Python 3.11.17（`D:\anaconda\envs\yolov12`）、pytest 9.2.0、PostgreSQL 17.11、Redis 5.0.7（`192.168.42.26:6379`）、Node v22.22.1/npm 10.9.4、DeepSeek `deepseek-chat`。
- 产出：本文件 + `summary.md` + `rereview.md`（`evidence/review/`）+ 日志/脚本（`evidence/acceptance/`）。
- 结论：**PASS（有条件）**。三个创新点、工单闭环、R1–R5 复审、测试/覆盖率/前端构建/build.ps1/Redis 与视频/API 冒烟均通过；发现 **3 项非阻断的不一致/打包卫生问题**（见 §6），须由 docs/build 在报告定稿前修正。无阻断级问题。

## 1. 验收范围与方法

| 维度 | 方法 |
|---|---|
| 契约符合性 | 对照 `docs/DESIGN_CONTRACT.md` §0/§4/§5/§8/§9 与 `docs/API.md` 冻结清单 |
| 创新点 1/2/3 | 领域层独立脚本 `evidence/acceptance/scripts/acceptance_domain.py`（40 项断言）+ API 测试 + 真实 LLM/视频冒烟 |
| 测试与覆盖率 | `pytest tests --cov=app --cov-report=term-missing --cov-report=json:...` |
| 前端 | `npm run build`、`npm run lint` |
| 构建 | `scripts/build.ps1` 全流程 + 产物 zip 检查 + 与 t14 产物对比 |
| 运行时 | Redis ping、真实视频任务、FastAPI TestClient 冒烟、`scripts/verify.ps1` |
| 复审 | 逐条 R1–R5 源码/测试/复现核对，见 `evidence/review/rereview.md` |
| 报告数字 | 逐项对照 evidence 原始文件；不一致列于 §6 |

## 2. 创新点 1：知识库检索与引用来源（PASS）

运行 `python ..\evidence\acceptance\scripts\acceptance_domain.py`（exit 0，40/40 PASS；日志 `domain-smoke.log`）：

| 检查 | 实测 | 结论 |
|---|---|---|
| 知识库条目 | **27**（version 1.0.0，updated_at 2026-11-29） | 符合契约 §4.1 |
| 模型标签覆盖 | `model_labels` 并集 **50** ≥ 46；契约点名 12 个英文标签全部映射 | PASS |
| 检索 | `稻飞虱`、`rice planthopper`、`RICE  PLANTHOPPER`、`褐飞虱`、`Rice_Planthopper` 全部命中（大小写/空格/下划线不敏感） | PASS |
| 引用来源 | 稻飞虱 sources 含知识库 1 条 + 推广中心规范 1 条；建议卡 sources 含知识库/历史记录 | PASS |
| 未收录分支 | `kb_missing` sources 至少 1 条“知识库未收录该害虫” | PASS |

## 3. 创新点 2：四级风险与可解释原因（PASS）

| 场景 | 输入 | 结果 | 原因示例（可核对数字） |
|---|---|---|---|
| 零检出 | 稻飞虱 count=0 conf=.9 | low / score 0 | 未检出说明 |
| 低风险 | count=5 | low | 数量/阈值 |
| 中风险 | count=15 | medium | 数量/阈值 |
| 高风险 | count=30 | high | 数量/阈值 + 生育期（分蘖期 1.2） |
| 严重 | count=46 conf=.92，历史 12→18→31 | **severe / 98** | “检测数量为 46，超过知识库阈值 22 的 2.1 倍”“近 7 天数量增长 158%”“近 3 次检测数量分别为 12、18、31，呈持续上升趋势”“当前处于分蘖期，属于高风险生育阶段（生育期系数 1.2）” |

- 四级枚举 `low/medium/high/severe` 齐全；零检出 low/0；原因含数量、阈值、趋势、生育期、温湿度（28℃/85%）；`FactorBreakdown` 供专家视图。
- 证据：`domain-smoke.log` §B。

## 4. 创新点 3 与报告要求：5 类分支 / 6 部分卡 / 4 角色视图（PASS）

### 4.1 5 类分支（`domain-smoke.log` §C）

| 分支 | 触发输入 | 实际 branch | 关键规则校验 |
|---|---|---|---|
| standard | 46 头 conf≥.5 单害虫 KB 命中 | standard | 6 部分完整 |
| low_confidence | conf=0.3 | low_confidence | 立即处置第一条“先由农技人员确认害虫种类…”；无用药建议 |
| kb_missing | 未知害虫 | kb_missing | 第一条“采集样本送检并上传清晰图片”；sources 标明未收录 |
| multi_pest | 稻飞虱+稻纵卷叶螟 | multi_pest | priority_list 降序（1/2）；risk_judgment 第一项“优先级 1：…” |
| sudden_rise | 10→20→40 | sudden_rise | 风险判断/立即处置显式写“近 3 次检测数量 10、20、40” |

### 4.2 6 部分处置卡与角色投影

- 必填字段（契约 §4.3）齐全：`detection_id/pest_name/crop/growth_stage/risk_level/risk_score/risk_reasons/immediate_actions/short_term_actions/monitoring_plan/escalation/sources/disclaimer` + `sections/branch/priority_list/factor_breakdown/trend_series/work_order_id`。
- `sections` 恰为 6 键：`risk_judgment, immediate_actions, short_term_actions, monitoring_plan, escalation, evidence_and_records`；disclaimer 为固定中文文案；monitoring_plan 含复查 24h/采样 5 点/升级阈值 80。
- 4 角色（`domain-smoke.log` §D）：

| 角色 | detail_level | visible_sections | 特有内容 |
|---|---|---|---|
| user（farmer） | brief | 4 部分（risk_judgment/immediate/monitoring/escalation） | 无 factor_breakdown |
| operator | field | 5 部分 | `field_tasks`（地块/采样点/照片要求） |
| expert | full | 6 部分 | `factor_breakdown/trend_series/sources` |
| admin | full | 6 部分 | `admin_notes`（3 条） |

## 5. DeepSeek 真实调用、知识库约束与模板降级（PASS）

### 5.1 真实调用（本次验收重跑，证据 `evidence/acceptance/llm-live.json`）

命令：`cd backend; python scripts/llm_live_smoke.py`（结果先快照到 acceptance，再恢复 `evidence/llm/deepseek-live.json` 原文件，SHA256 前后一致：`61668A24…5ED0C8`）。

| 项 | 本次实测 | 原 t2 证据 |
|---|---|---|
| status/provider | `llm` / `deepseek` | 同 |
| 延迟 | **2929.5 ms** | 3498.22 ms（时点不同，属正常波动） |
| expert_notes 长度 | **393 字** | 408 字 |
| usage | 718 prompt + 290 completion = 1008 tokens | 1016 tokens |
| Key 输出 | 仅 `key_fingerprint=len=35,prefix=sk-***` | 同 |

### 5.2 expert_notes 合规检查

- 数字/事实均来自规则引擎与知识库：46 头、阈值 22、2.1 倍、近 7 天 +158%、12/18/31、severe/98、温湿度高发区间。
- 处置建议逐句可映射到知识库 `稻飞虱` 条目 `measures.immediate/short_term/escalation` 与 `cautions`（排水晒田、盘拍法、保护蜘蛛/黑肩绿盲蝽、统防统治、轮换用药等）。
- **未出现具体农药名称或剂量**：对常见农药名（吡虫啉/噻嗪酮/烯啶虫胺/吡蚜酮/啶虫脒/毒死蜱/乐果/敌敌畏/三唑磷/噻虫嗪/异丙威/扑虱灵 等）正则扫描 **0 命中**；仅出现“按当地植保部门指导选用登记药剂”“遵循农药标签/安全间隔期”等知识库既有合规表述。
- 未出现知识库之外的新来源标题；`sources` 由规则引擎固定给出（知识库+推广中心规范+历史记录），LLM 不生成来源。
- 结论：满足契约 §4.5“只能引用知识库内容、不得新增农药名称/剂量、不得编造来源”。

### 5.3 模板降级

- `LLMAdvisor(api_key=" ")` → `status=fallback_no_key`、`provider=template`、expert_notes 278 字（基于知识库模板）；`domain-smoke.log` §E PASS。
- 单测覆盖 `fallback_no_key`、`fallback_error`（超时/JSON 解析失败/异常）、Key 脱敏等：`backend/tests/domain/test_llm_advisor.py`，全量测试通过。

## 6. 工单闭环、统计与越权拦截（PASS）＋ R1–R5 复审（PASS）

### 6.1 闭环与统计（领域脚本 §F + API 测试）

- 创建→指派（expert→operator，due_at=+24h）→现场复核（sample_points=5/observed=20）→上传处置后照片→关闭（improved）→统计：
  - 工单 `status=closed`、`effectiveness=improved`、`closed_at` 写入；
  - `compute_stats`：total=1、closed=1、completion_rate=1.0、effectiveness.improved=1、overdue=0；
  - `derive_alert_status(["closed"]) == "closed"`。
- 越权/证据门槛：
  - 非指派人关闭 → `WorkOrderPermissionError`（API 403）；
  - 无处置后照片关闭 → `WorkOrderValidationError`（API 400）；
  - 空地块创建 → 校验错误；角色伪造/非法指派由 §6.2 复审覆盖。

### 6.2 R1–R5 复审（详见 `evidence/review/rereview.md`）

| 原意见 | 级别 | 修复验证 | 复审结论 |
|---|---|---|---|
| R1 close 缺归属/证据 | blocker | Q3 复现 2 例由失败转通过；`test_close_requires_assignee_and_after_photo` 等 | **关闭** |
| R2 assign 角色伪造 | high | farmer 伪装 400、姓名忽略、角色一致性 400 | **关闭** |
| R3 照片非原子/孤儿 | medium | 多文件第 2 张非法→400 且无目录；≤5 张；magic 校验 | **关闭** |
| R4 错误码依赖中文 | medium | `WorkOrderPermissionError(403)`/`StateError|ValidationError(400)`，grep 无中文子串映射 | **关闭** |
| R5 预警状态/并发 | medium | `derive_alert_status` + 行锁 + 终态拒建单 + 并发测试 | **关闭** |

- 命令：`pytest evidence/review/repro/test_pr_blockers.py -p tests.api.conftest` → **4 passed**（exit 0，`rereview-repro.log`）；`pytest tests/domain/test_work_order.py tests/api/test_work_orders_api.py` → **31 passed**（exit 0，`rereview-workorder-tests.log`）。
- 复审后缺陷统计：原 5 条全部关闭；新增 blocker/high **0**；低风险观察 1 条（照片 commit 后 refresh 失败的 500 边界），不阻塞。

## 7. 测试、覆盖率、前端构建、构建与运行时冒烟（PASS）

### 7.1 后端测试与覆盖率

- 命令：`cd backend; python -m pytest tests --cov=app --cov-report=term-missing --cov-report=json:../evidence/acceptance/coverage-final.json`
- 结果：**122 passed, 1 skipped, 16 warnings in 71.76s，exit 0**（`backend-tests.log`）。
- 覆盖率：**69%**（1786/2592 行，42 文件；`coverage-final.json` totals 一致）；`app/domain/work_order.py` **94%**；`app/services/video.py` 49%、`video_pipeline.py` 77%（与 t9/evidence 一致）；API 层 48% 属 TestClient 线程统计口径（t2/fix-log 已说明）。
- `pytest tests/test_defects.py` → **8 passed**（exit 0，`test-defects.log`），D1–D3 修复回归通过。

### 7.2 前端

| 命令（cwd=`frontend`） | 退出码 | 关键结果 | 日志 |
|---|---|---|---|
| `npm run build` | 0 | Vite built in **17.62s**；主 JS **2,120.61 kB / gzip 624.84 kB**；仅有 chunk>500kB 提示 | `frontend-build.log` |
| `npm run lint` | 0 | 0 error / 0 warning | `frontend-lint.log` |

### 7.3 `scripts/build.ps1` 与产物

- 全流程：`clean 0.15s / compile 27.72s / test 57.39s / package 2.42s，总 87.72s，exit 0`（`build-run-2.log`）。
- 产物（清理测试残留后重建）：`dist/yolopest-1.0.0.zip`，**2,256,994 B**，**521 条目**（含 BUILD-INFO），SHA256 `2BE62535629511723AB057AC1B330596439B0FC3762BCE4A7DF0530BAAFC2106`；排除 `node_modules/evidence/model_weights/.git/.env/backend/.env.development` 命中 0；含 `frontend/dist` 5 文件。逐条目大小/SHA256 清单：`evidence/acceptance/zip-contents.txt`（521 行，脚本 `scripts/zip_manifest.py`）。
- 与 t14 产物对比（`evidence/build/artifacts/yolopest-1.0.0-build7.zip`，534 条目/8C22BBC5…）：t14 zip 内含 **13 张测试生成的处置照片**（`backend/app/static/disposal/<uuid>/*.jpg`）；剔除后 **521/521 条目名一致，仅 README.md 与 BUILD-INFO.txt 内容不同**（README 为 t18 后更新；BUILD-INFO 为时间戳/日志路径）。详见 §8 不一致 I2。
- 结论：构建可成功、可复现（内容维度），但需清理测试残留/在 build.ps1 排除 disposal 目录。

### 7.4 Redis 与真实视频任务

- `video_smoke.py`（真实 Redis + 真实 YOLO + 合成 1s/30 帧视频）：`Redis ping=True 1.7ms`；`create_task` → `completed` 总耗时 **2.90s**；`processed_frames=30`、`video_length=1.0`、结果 30 条；时间戳前 5 帧 `0/33/66/100/133`（30fps 正确）；标注 webm **4,680 B / 30 帧可解码**（`video-smoke.log`，exit 0）。
- 注：日志中的中文因 cmd 重定向编码显示为乱码，文件本身为 UTF-8 字节；关键数字可读。

### 7.5 API 冒烟

- `api_smoke.py`：应用装配 **56 routes**；15 个新增端点全部存在；`GET /` 200；无 token 访问 `/api/knowledge/pests`、`/api/risk/alerts`、`/api/work-orders` 均 **401**（`api-smoke.log`，exit 0）。
- 另有 `pytest tests/api`（全量测试内含 40 个 API 用例）通过。

### 7.6 安全与一致性校验

- `scripts/verify.ps1`：**42/42 通过，0 失败**（`verify.log`、`verify-final.log`，exit 0）。
- 密钥：验收脚本/日志不含完整 Key（`llm-live.json` 仅脱敏指纹）；`evidence/acceptance/` 全量扫描 `sk-…`/`123456`/password 赋值 **0 命中**；t18 历史扫描 810 blob + 工作区 **0 命中**。
- 证据一致性：关键数字均可在原始 JSON/日志复核（见 §8）。

## 8. 报告将引用数字的核对表（与 evidence 对照）

| # | 报告/文档将引用的数字 | evidence 来源 | 验收复核值 | 一致性 |
|---|---|---|---|---|
| 1 | 源文件数 / 有效代码行 | 本次新增 `evidence/acceptance/scripts/count_source.py` + `source-metrics.log` | **182 文件 / 17,147 有效行**（backend/app 50/4757 + frontend/src 128/11844 + backend/scripts 4/546）；加构建脚本 184/17,618；测试另 15/2,190；满足模板“≥10 文件、≥800 行” | ✅ 新口径，需报告采用 |
| 2 | 团队贡献代码量 | `git diff 152762d..HEAD --numstat`（`source-metrics.log`） | 代码类 **74 文件 +13,738 行**（backend/app 20/+3839、tests 14/+2630、frontend 34/+6146、scripts/ci 6/+1123）；总变更 347 行记录 | ✅ 可复算 |
| 3 | 覆盖率 | `evidence/acceptance/coverage-final.json`、`backend-tests.log` | **69%**（1786/2592，42 文件）；work_order 94% | ✅ 与 t14/t13 一致 |
| 4 | 复杂度前后 | `evidence/refactor/metrics.md`、`logs/metrics-b3.json` | `_process_video` 154/97/CC15 → **54/44/CC6**；重复块 0；通过率 122/123=**99.19%** | ✅ |
| 5 | 构建耗时/产物 | `build-run-2.log`、`dist/yolopest-1.0.0.zip`；t14 `final-build.md`/`artifact-compare.json` | t15 干净重建：**87.72s**，zip **2,256,994 B / 521 条目 / SHA 2BE62535…**；t14 build-7：91.68s，534 条目/8C22BBC5…（含 13 张测试照片） | ⚠️ I2/I3：需统一口径 |
| 6 | 依赖规模 | `evidence/deps/report-data.md`、`npm-tree.json`、`dependency-analysis.json` | 直接依赖 **25**、唯一包 **542**、传递 **517**、最大深度 **9**、节点 1386 | ✅ |
| 7 | 漏洞数 | `npm-audit.json`、`report-data.md`、`pip-audit.json` | 升级后 npm **22**（0 critical/15 high/4 moderate/3 low）；pip-audit **87 包中 8 个有漏洞/156 条**；许可证 484 包/0 GPL | ✅ |
| 8 | 审查意见数与重合度 | `evidence/review/review-record.md`、`comparison.md`、`rereview.md`、`ai-review.md` | 人工 **5**（1 blocker/1 high/3 medium）；AI **9**（7 有效/2 误报）；静态 143 原始告警/1 条高价值信号；人工↔AI Jaccard **62.5%**、人工↔静态 **11.1%**、AI↔静态 **10.0%**、三方 **9.1%**；复审后未关闭 **0** | ✅（注意口径与时点） |
| 9 | 文档抽查错误率 | `evidence/docs/ai-consistency.md` | **20 项 / 13 错 = 65%**（初查 12/20=60%）；修正复核 13/13；分项 60/62.5/66.7/75% | ✅ |
| 10 | 文档规模 | `evidence/acceptance/check-docs.log`（本次复跑）、`evidence/docs/logs/check-docs.log`（t13） | **16 Markdown / 50 内部链接 / 193 标题 / 44 代码块 / 2 workflow / 0 错误**；IMPORTANCE 197 中文字符 | ⚠️ 标题数 193 vs t13 192（I4） |
| 11 | 测试数量 | `backend-tests.log`、`test-defects.log`、`rereview-*.log` | **122 passed / 1 skipped**；test_defects **8 passed**；工单相关 **31 passed**；R1–R5 复现 **4 passed** | ⚠️ CHANGELOG/final-check 仍写 120（I1） |
| 12 | LLM live 指标 | `evidence/acceptance/llm-live.json`、`llm-live.log`；t2 `evidence/llm/deepseek-live.json` | 本次 **2929.5ms / 393 字 / 1008 tokens**；t2 3498.22ms/408 字/1016 tokens | ✅ 时点不同，报告引用需注明 |
| 13 | 安全/校验 | `verify.log`、t18 `evidence/security/*` | verify **42/42**；历史+工作区 Key 扫描 **0 命中** | ✅ |

## 9. 不一致与需修正项（交给对应成员）

### I1【docs，非阻断】测试数字 120 vs 122
- 位置：`CHANGELOG.md:20`、`evidence/docs/final-check.md:14,18,27,74` 仍写 **120 passed/1 skipped**；`README.md:130` 已写 **122 passed/1 skipped**；t14/t15 实测均为 122（+2 为 t9 新增 D2-b 用例）。
- 影响：报告若引用 CHANGELOG/final-check 会与最终测试数矛盾。
- 建议：docs 将上述 4 处更新为 122，或明确标注“120 为 t13 时点、最终 122”；报告统一引用 `backend-tests.log` 的 122/1。

### I2【build，非阻断】t14 最终 zip 含 13 张测试生成照片
- 事实：`evidence/build/artifacts/yolopest-1.0.0-build7.zip`（t14 最终产物）含 `backend/app/static/disposal/<uuid>/<hash>.jpg` ×13；这是 API/评审测试上传遗留，被 `build.ps1` 打包（构建排除列表未排除 `backend/app/static/disposal`）。
- t15 处置：验收前清理该目录并重建 → 521 条目、2,256,994 B、SHA `2BE62535…`；与 t14 zip 剔除 13 张照片后 521/521 条目名一致，仅 README/BUILD-INFO 不同。
- 影响：发布包携带测试照片（隐私/体积/可复现性）；t14 的“534 条目”数字不可直接作为干净产物口径。
- 建议：`scripts/build.ps1` 的 `$excludeDirNames` 增加 `backend/app/static/disposal`（或 package 前清理）；测试自身 `finally` 清理上传目录；报告表 8/§7.5 使用清理后的 521 条目/2BE6… 或注明 t14 数字含 13 张测试照片。

### I3【build/docs，非阻断】构建数字时点混用风险
- t14 build-7：总 91.68s、534 条目、SHA `8C22BBC5…`；t15 干净重建：87.72s、521 条目、SHA `2BE62535…`。zip SHA 因 BUILD-INFO 时间戳/日志路径天然不同，内容维度（除 README/BUILD-INFO）一致。
- 建议：报告表 8/§7.5 只用一组构建数字并注明“t14 或 t15 干净重建”；不要把 534 与 521、8C22 与 2BE6 混用；两次构建一致性用 t14 `artifact-compare.json`（534/533 一致）或 t15 对比结论说明。

### I4【docs，非阻断】check_docs 标题数 193 vs 192
- 本次复跑：16 Markdown / 50 链接 / **193 标题** / 44 代码块 / 2 workflow / 0 错误；t13 `final-check.md` 记 192。差 1 可能来自 t13 后文档小改。
- 建议：报告引用最新 `evidence/acceptance/check-docs.log` 的 193，或 docs 复核后统一。

### I5【流程，非阻断】验收运行改动了 build 证据
- `scripts/build.ps1` 运行后 `evidence/build/build-run.json` 被更新（M），并新增 `evidence/build/logs/build-20261129-183835.log`、`build-20261129-184148.log`。这是脚本固有行为，非 QA 手写；请队长决定提交或恢复（QA 不执行 git 写操作）。

## 10. 可复现性与无编造检查

- 所有关键命令本次重跑：后端全量测试/覆盖率、test_defects、R1–R5 复现、工单测试、前端 build/lint、build.ps1、verify.ps1、check_docs、LLM live、视频任务、API 冒烟；退出码与日志见 §7/§8。
- 日志均为原始命令输出（UTF-8；cmd 重定向下中文可能显示乱码，但数字/退出码可读）；关键 JSON（coverage/deps/docs/llm）可程序化复核。
- 未发现编造：报告候选数字均能定位到 evidence 文件；唯一“新口径”是源码规模（I 表 #1），已附脚本与日志。
- 未修改业务源码；工作区仅有 `evidence/acceptance/**`、`evidence/review/rereview.md`、`evidence/build/build-run.json`（脚本生成）与 build 日志变更；`evidence/screenshots/` 为其他成员未跟踪文件。

## 11. 遗留风险与限制

1. CI（GitHub Actions）无远端，未在真实 Runner 触发；docs.yml/ci.yml 仅本地等价验证（t12/t14 已记录）。
2. Docker 路线未验证（docs/DEPLOYMENT.md 已标注）。
3. DeepSeek Key 仍在本机 `.env`/`backend/.env.development`（gitignored），t18 要求轮换；验收未读取/输出 Key。
4. LLM live 延迟/长度随模型波动（2929.5 vs 3498.2ms；393 vs 408 字）；报告应引用同一次运行并注明时点。
5. 覆盖率 API 层 48% 偏低（TestClient 线程统计 + 错误分支多），报告引用时按 t2/fix-log 口径说明。
6. 照片上传 submit 后 refresh 失败的 500 边界（低风险观察）未修复，不影响验收。


## 12. 补充（2026-11-29 18:55，build I2/I3 收口复核）

build 已针对 I2/I3 提交修复（`01146b0` 排除处置照片与覆盖率产物、`ab5e802` 说明 t15 记录口径；HEAD `ab5e802`），QA 复核如下：

1. **I2 修复**：`scripts/build.ps1:271-274` 已加入 `htmlcov` 目录、`backend/.coverage|coverage.xml|coverage.json|.coverage` 文件与 `backend/app/static/disposal/` 前缀排除。package-fix 探针验证：`evidence/build/build-run-package-fix.json`（package exit 0，**520 条目/2,253,824 B**，探针未进包，`logs/t18-package-fix.log`）。
2. **I3 口径**：build-8 canonical 产物 `evidence/build/artifacts/yolopest-1.0.0-canonical.zip`：**520 条目 / 2,253,857 B / SHA256 6555D414C15C86F5C660BBFEB42AC1C14CE5709D5C41013AE6131936580DBEA2**（无处置照片、无 `.coverage`；早于 `report/out` 最新 docx）。t14 vs t15 对比见 `evidence/build/artifact-compare-t14-vs-t15.json`（534 vs 521，仅移除 13 张照片；差异文件仅 README.md/BUILD-INFO.txt），与 QA 结论一致。
3. **QA 复核发现（对 §7.3 的补正）**：t15 的 521 条目 zip（`evidence/build/artifacts/yolopest-1.0.0-t15-clean.zip`，2,256,994 B/SHA 2BE62535…）实际仍含 **`backend/.coverage`**（pytest-cov 产物）。§7.3 “干净 zip” 仅指“已清掉 13 张处置照片”，应补注“含 .coverage”；t15 的 521 与 build-8 的 520 差异即为该文件。
4. **报告表 8/§7.5 推荐口径（二选一，不得混用）**：
   - 与 t15 验收一致：**521 条目 / 2,256,994 B / SHA 2BE62535…**，注明“含 backend/.coverage（pytest-cov 产物）”（本轮验收数字）；
   - 或彻底无测试产物：**520 条目 / 2,253,857 B / SHA 6555D414…**（build-8 canonical，注明“早于 report/out 定稿”）。
   - 构建耗时用 t15：**87.72s（clean 0.15 / compile 27.72 / test 57.39 / package 2.42）**；不要与 t14 的 534/91.68s 混用。
5. `dist/yolopest-1.0.0.zip` 已被 build 恢复为 t15 521 产物；`evidence/build/build-run.json` 现为 build-8（520/82.57s），t15 数字以 `evidence/acceptance/build-run-2.log`、`logs/build-20261129-184148.log`、`artifacts/yolopest-1.0.0-t15-clean.zip` 为准（build 已在 `final-build.md` §0.1 说明）。
6. `scripts/verify.ps1` 复核 **42/42 exit 0**；当前 HEAD `ab5e802`，工作区仅 report/out 等 report 成员文件未跟踪。

结论：I2/I3 的 build 侧修复与证据已复核通过；t15 原 PASS（有条件）结论不变，上述第 3/4 点为报告引用时的口径要求。
