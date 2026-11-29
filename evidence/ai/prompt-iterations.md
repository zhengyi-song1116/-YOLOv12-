# AI 辅助编程提示词迭代记录（3 轮）

## 0. 记录性质与可核查边界

| 轮次 | 性质 | 依据 |
|---|---|---|
| 第 1 轮（B1） | **任务记录重建**：不是原始对话转录，由 t17 依据 `docs/DESIGN_CONTRACT.md` §4/§5、t2/B1 任务描述、最终代码与测试证据回溯整理；不虚构对话原文 | `evidence/test/backend-tests.md`、`evidence/test/api-tests.md`、`backend/app/domain/**`、`backend/tests/**` |
| 第 2 轮（B4） | **任务记录重建**：依据 Q3 的 `review-record.md`（R1–R5）、B4 `fix-log.md`、Q3 复现脚本与测试日志整理 | `evidence/review/review-record.md`、`evidence/review/fix-log.md`、`evidence/review/logs/b4-*.log` |
| 第 3 轮（B3） | **原始记录**：t9/B3 执行时写入本文件的第 3 轮，来源为真实任务提示、Q2 缺陷证据与测试反馈 | `evidence/debug/defects.md`、`evidence/debug/scripts/`、`backend/tests/test_defects.py`、`evidence/refactor/metrics.md` |

> 三轮的共同口径：每轮只调整一个变量，避免“提示词、功能范围、评审约束、缺陷修复”混在一起导致无法归因。

| 轮次 | 唯一调整变量 | 保持不变 |
|---|---|---|
| 第 1 轮 | 功能范围：从契约定义到可运行后端 | 环境/技术栈、角色模型 |
| 第 2 轮 | 评审约束：R1–R5 的权限/证据/错误码/并发 | 第 1 轮功能范围与 API 路径 |
| 第 3 轮 | 缺陷修复：D1/D1-b/D2/D2-b/D3 | 第 1/2 轮功能与评审约束；不扩功能 |

结构化数据同步在 `evidence/ai/prompt-summary.json`（三轮采纳、人工修正条目、分类计数、终版统计）。

---

## 第 1 轮（B1：按契约生成知识库/风险/建议/工单 API）

### 1.1 任务提示（≤50 字摘要）

> **按契约§4/§5实现知识库、风险预警、处置建议、工单闭环与API**（32 字）

提示来源：`docs/DESIGN_CONTRACT.md` §3–§5、t2 [B1] 任务描述、M1 环境契约。目标是“功能从 0 到 1”，尚未引入 Q3 评审约束。

### 1.2 AI 产出摘要

- **知识库**：`backend/data/pest_knowledge.json` 27 条，覆盖模型 46 个英文标签与稻飞虱；每条含危害权重、阈值、生育期系数、measures、sources、cautions。
- **领域层 4 模块**：`knowledge.py`、`risk.py`、`advice.py`、`work_order.py`，纯标准库 + dataclass，不 import fastapi/sqlalchemy/openai/redis。
- **API/模型/Schema**：`/api/knowledge`、`/api/risk`、`/api/work-orders` 三组端点；`RiskAlert`/`WorkOrder` JSONB 模型；3 组 schema；`expert` 角色与路由注册。
- **LLM**：`llm_advisor.py` 惰性导入 openai、DeepSeek 20s 超时、JSON 解析、模板降级；`scripts/llm_live_smoke.py` 真实调用。
- **测试/覆盖率**：B1 实测 **96 passed / 1 skipped**；`app/domain` 92.88%，新增逻辑 85.29%；DeepSeek live 3498.22ms/1016 tokens。

证据：`evidence/test/backend-tests.md`、`evidence/test/api-tests.md`、`evidence/test/coverage.json`、`evidence/llm/deepseek-live.json`。

### 1.3 采纳情况

- **采纳**：知识库结构化字段与 46 标签映射；§4.2 确定性评分公式；§4.3 六部分建议卡与 5 分支；§4.6 工单状态机与统计；DeepSeek 惰性导入 + 模板降级。
- **人工修改**：见下表 8 项（按最终代码/测试回溯，不是虚构的对话轮次）。
- **否决**：无。

### 1.4 人工修改内容与原因分类（8 项）

| ID | 分类 | 文件 | 修改内容/原因 | 证据 |
|---|---|---|---|---|
| R1-L1 | 逻辑 | `backend/app/api/risk.py` | `POST /risk/assess` 权限由 field_staff 改为 `require_user`；契约 §5 为 user+，农户必须能评估 | `tests/api/test_risk_api.py::test_assess_success_for_farmer_role` |
| R1-L2 | 逻辑 | `backend/app/domain/advice.py` | advice 顶层补充 `count/confidence`；operator 的 risk_judgment 使用真实数量而非 `density_ratio`，避免角色投影数据错误 | `tests/domain/test_advice.py::test_role_projection_visible_sections` |
| R1-L3 | 逻辑 | `backend/app/services/llm_advisor.py` | LLM 返回非 JSON/缺 `expert_notes` 时抛解析错误并走 `fallback_error`，不直接采用原文 | `tests/domain/test_llm_advisor.py::test_unusable_llm_content_falls_back` |
| R1-B1 | 边界 | `backend/app/domain/risk.py` | `confidence` 截断 [0,1]、`count<0` 抛错、`threshold<=0` 按 1、空 items/crop/stage 校验 | `tests/domain/test_risk.py` |
| R1-B2 | 边界 | `backend/app/domain/risk.py` | 历史按日期排序、忽略未来日期、负数量拒绝；趋势/进度使用规范化序列 | `tests/domain/test_risk.py::test_history_sorted_and_future_ignored` |
| R1-B3 | 边界 | `backend/app/api/risk.py` | `Detection.results` 聚合与手工 items 合并；空 items、非法 crop/stage/plot、detection_id 不存在分别 400/404 | `tests/api/test_risk_api.py` |
| R1-S1 | 风格 | `backend/app/domain/*.py`、`backend/app/api/*.py` | 统一中文 docstring/类型注解，清理未使用导入，保持 domain/API 分层 | `backend/app/domain/`、`evidence/test/backend-tests.md` |
| R1-SEC1 | 安全 | `backend/app/services/llm_advisor.py`、`evidence/llm/deepseek-live.json` | Key 仅从 .env/环境变量读取，日志只输出脱敏指纹；提示词禁止新增农药名称/剂量或编造来源；实测失效 `.env.development` Key 401 时适配器正常降级 | `evidence/llm/deepseek-live.json` |

分类计数：**逻辑 3、边界 3、风格 1、安全 1**（合计 8）。

### 1.5 结果

- 本轮建立可运行后端与 92.88% 的 domain 覆盖率；B1 测试 96 passed/1 skipped。
- 遗留到 Q3 的已知差异：close 归属/证据门槛、assign 角色信任、照片原子性、错误码文案耦合、预警状态回写（第 2 轮修复）。

---

## 第 2 轮（B4：Q3 评审 R1–R5 驱动修订）

### 2.1 任务提示（≤50 字摘要）

> **按Q3评审R1-R5修复关闭/指派/照片/错误码/预警状态并补测试**（33 字）

输入：`evidence/review/review-record.md`（R1 blocker、R2 high、R3–R5 medium）、`evidence/review/fix-log.md`。本轮只增加约束，不扩展功能。

### 2.2 AI 产出摘要

- R1：`close` 双层校验（domain：被指派/admin + review_record + photos_after≥1；API：`_ensure_assignee`，admin 例外）。
- R2：assign 从数据库校验目标真实 role，忽略客户端 `assignee_role/assignee_name`。
- R3：照片先全量校验（≤5 张、≤5MB、jpg/png/webp + magic bytes），全部通过才落盘；失败回滚清理。
- R4：`WorkOrderPermissionError`→403、`StateError/ValidationError`→400，不再解析中文子串。
- R5：`derive_alert_status` + `SELECT ... FOR UPDATE` 行锁；多工单/终态建单约束。

### 2.3 采纳情况

- **采纳**：Q3 的 R1–R5 全部采纳；R1 admin 例外按契约 §5 与前端 `isAssignee || admin` 保留；R2 缺失用户按 captain 要求改为 400。
- **人工修改**：见下表 9 项；无否决。
- **结果**：Q3 复现脚本 **4 passed**；工单相关 31 passed；除并行新增的 `tests/test_defects.py` 外 112 passed/1 skipped；B4 当时全量 114 passed/6 failed（6 项为 B3 范围 D1–D3），B3 修复后全量 **122 passed/1 skipped**。

### 2.4 人工修改内容与原因分类（9 项）

| ID | 分类 | 文件/位置 | 修改内容/原因 | 证据 |
|---|---|---|---|---|
| R2-L1 | 逻辑 | `domain/work_order.py::close`、`api/work_orders.py::close_order` | R1：close 必须由被指派人或 admin 执行，且 review_record 非空、photos_after≥1 | `evidence/review/fix-log.md` §R1；`tests/domain/test_work_order.py::test_close_requires_assignee_or_admin_and_evidence` |
| R2-L2 | 逻辑 | `domain.derive_alert_status`、`api._refresh_alert_status` | R5：预警状态按该预警全部工单推导，避免单工单关闭/取消误置终态或回退 | `tests/api/test_work_orders_api.py::test_alert_status_only_terminal_when_all_orders_terminal` |
| R2-B1 | 边界 | `api._ensure_assignee`、`close_order` | R1：API 先拦截非指派人（403），状态/证据错误（400）；admin 例外 | `evidence/review/repro/test_pr_blockers.py`（4 passed） |
| R2-B2 | 边界 | `api.assign_order`、`_staff_role` | R2：目标用户真实 role 必须 operator/expert；不存在/非法 400；`assignee_role` 仅一致性校验、`assignee_name` 忽略 | `tests/api/test_work_orders_api.py::test_assign_rejects_role_spoof_and_ignores_client_name` |
| R2-B3 | 边界 | `api.upload_photos`、`_photo_magic_ok` | R3：≤5 张、单张≤5MB、jpg/png/webp + magic bytes；全部校验后落盘，失败回滚清理 | `tests/api/test_work_orders_api.py::test_photo_upload_multi_file_is_atomic` |
| R2-S1 | 风格 | `domain/work_order.py:56-82`、`api._raise_error` | R4：新增异常层级与 `http_status`，状态码不再依赖中文文案 | `tests/domain/test_work_order.py::test_work_order_error_is_value_error` |
| R2-SEC1 | 安全 | `api._staff_role`、`assign_order` | R2：阻止 farmer 通过 `assignee_role` 伪装 operator/expert（权限提升） | `evidence/review/repro/test_pr_blockers.py::test_pr_r2_assign_role_spoof_should_be_rejected` |
| R2-SEC2 | 安全 | `api.upload_photos`、`_cleanup_uploads` | R3：写盘/commit 失败回滚删除本请求文件，避免孤儿照片与静态 URL 可访问 | `evidence/review/fix-log.md` §R3 |
| R2-SEC3 | 安全 | `api._get_order/_get_alert`、`create/close/cancel` | R5：`SELECT ... FOR UPDATE` 行锁 + 终态预警拒绝建单，防并发覆盖与生命周期回退 | `tests/api/test_work_orders_api.py::test_concurrent_close_only_one_succeeds` |

分类计数：**逻辑 2、边界 3、风格 1、安全 3**（合计 9）。

### 2.5 结果证据

- Q3 复现：`pytest ..\evidence\review\repro\test_pr_blockers.py -p tests.api.conftest -q` → **4 passed**（`evidence/review/logs/b4-repro.log`）。
- 工单相关 31 passed（`b4-targeted.log`）；除并行 defect tests 112 passed/1 skipped（`b4-tests-no-defects.log`）。
- 全量：B4 当时 114 passed/6 failed（`b4-full-suite.log`，6 项为 B3 范围）；B3 后 122 passed/1 skipped（`evidence/refactor/logs/pytest-after-b3.log`）。

---

## 第 3 轮（B3：D1–D3 缺陷修复，原始记录）

- 时间：2026-11-29 17:50–18:10（Asia/Shanghai）
- 输入证据：`evidence/debug/defects.md`（Q2 独立定位）、`backend/tests/test_defects.py`（8 例回归）、`evidence/refactor/refactor-log.md`（B2 结构）
- 任务提示（V3.0，原文要点）：
  > 根据 Q2 的 evidence/debug/defects.md 修复 D1–D3（保持重构后结构与行为）：1) D1 timestamp/progress 均改用原始 frame_idx，D1-b 一并修复；2) D2 异常路径 finally 释放 VideoCapture/VideoWriter 并清理临时输出，修复 D2-b（loads/video_path 在 try 外）；3) D3 守卫 fps>0、frame_count>0、from_capture 不传播 ZeroDivisionError、空视频明确拒绝。验收 test_defects.py 8 passed、全量不低于 104 passed/1 skipped，真实 Redis E2E 前后对比。

### 3.1 提示词迭代与采纳

| 轮次 | 提示/反馈 | AI/代理候选动作 | 人工修改与采纳 | 分类 |
|---|---|---|---|---|
| V3.0 | 上述任务提示（先修逻辑/边界/资源） | 计划同时改 `iter_frames`、`compute_*`、`_process_video` | 采纳为总体顺序：D1→D3→D2→D2-b；先跑 `test_defects.py` 建立红灯基线 | 流程 |
| V3.1 | 测试反馈 D1：60fps timestamp 0/16/33（应 0/33/67），progress max 50 | 候选初稿仍保留 `processed_index` 作为时间戳输入（只调整计算精度） | **人工否决**：按 Q2 证据把 timestamp 与 progress 全部改用 `frame_idx`；`len(results)` 只作结果序号 | 逻辑（索引语义） |
| V3.2 | 测试反馈 D1-b：仅修 timestamp 后 progress 仍 50% | 候选初稿只改 `build_detection_record` | **人工补充**：`yield compute_progress(frame_idx, frame_count)`，D1-b 同步修复 | 逻辑 |
| V3.3 | 测试反馈 D3：`fps>=0` 仍除零 | 候选初稿添加 `try/except ZeroDivisionError` 吞掉异常 | **人工否决**：改守卫 `fps > 0`、`frame_count <= 0 → 0`；`from_capture` 归一化 0/负值；`open()` 校验 writer.isOpened 并释放 cap | 边界（防御式编程） |
| V3.4 | D2 故障注入：release=0、cap/writer 仍 open、临时 webm 残留 | 候选初稿只在 `except` 分支加 `session.release()` | **人工修正**：统一放 `finally`（成功/异常都释放），新增 `_safe_release` 清理 output；保留成功路径提前 release 以保证文件搬移前写完 | 安全/资源 |
| V3.5 | D2-b：缺 `video_path` 时 KeyError 逃逸、状态 pending | 候选初稿只给 `video_path` 加默认空字符串 | **人工修正**：把 `loads`/`video_path` 校验移入 `try`；异常统一写 `failed`；新增 `tests/test_video_fixes.py` 覆盖缺键与非法 JSON | 边界 |
| V3.6 | 静态度量：B3 初版 `_process_video` CC 13（接近原 15） | 候选初稿保持大 try 块 | **人工重构**：抽 `_safe_release`/`_safe_unlink`/`_finalize_success`，`_process_video` 降至 54 行/CC 6；不改变行为 | 风格/可维护性 |

### 3.2 采纳统计

- 采纳并保留：V3.0 总体顺序、V3.3 守卫方案、V3.4 finally 资源方案、V3.6 辅助函数拆分。
- 部分采纳后人工修正：V3.1（精度补丁→索引语义）、V3.2（仅 timestamp→同步 progress）、V3.5（默认值→try 内校验）。
- 否决：用 `try/except ZeroDivisionError` 吞异常（会掩盖元数据错误且无法保证 VideoWriter 可用）。
- 新增测试（人工补充）：`backend/tests/test_video_fixes.py` 2 项（D2-b 缺键/非法 JSON）；未修改 QA 的 `tests/test_defects.py` 断言。

分类计数：**逻辑 2、边界 2、风格 1、安全 1**（合计 6）。

### 3.3 结果

- `pytest tests/test_defects.py -q`：**8 passed**（修复前 6 failed / 2 passed）。
- 全量 `pytest tests`：**122 passed / 1 skipped / 0 failed**（B2 基线 104 passed/1 skipped）。
- 真实 Redis E2E：同一视频 SHA256 `5B31E95AFB1F4800`，结果字段/10fps timestamp 与基线一致；60fps D1 修复；异常路径 release=2、cap/writer=None；见 `evidence/video/e2e-after-fix.md`。
- 度量：`_process_video` 154 行/CC 15（原始）→ 77/7（B2）→ **54/6（B3）**；详见 `evidence/refactor/metrics.md`。

---

## 终版行（报告表 4 末行）

| 项 | 值 | 来源/口径 |
|---|---|---|
| 最终入库提交 | `af0e352`（`af0e35207f03bd9c27e3d84a31563dc6d9ab3bf2`，2026-11-29T18:06:45+08:00，`fix(video): 修复 D1-D3 并补回归与可维护性度量`） | `git show -s --format='%H%n%cI%n%s' af0e352`；截至生成时 HEAD |
| 后端有效修改行数 | **+8,198 / −200（净 +7,998）**，40 files | `git diff --numstat 152762d..HEAD -- backend`；按路径 backend 含 app/tests/data/scripts，未再过滤空行/注释（numstat 全量口径）。分组：app +3,839/−196；tests +2,630/−0；data +1,141/−0；scripts +572/−0；other +16/−4 |
| 测试终值 | **122 passed / 1 skipped / 0 failed** | `evidence/ai/pytest-final-t17.log`（t17 复跑 `pytest tests`，54.28s）；B3 原始日志 `evidence/refactor/logs/pytest-after-b3.log` |
| 覆盖率终值 | app **69%**；`services/video.py` 49%；`services/video_pipeline.py` 77% | `evidence/refactor/coverage-b3.json`、`logs/pytest-coverage-b3.log`（`pytest tests --cov=app`） |
| 三轮人工修正分类总计 | **逻辑 7、边界 8、风格 3、安全 5（共 23 项）** | `evidence/ai/prompt-summary.json` 的 `category_totals`，由三轮 `human_modification_items` 逐项计数 |

> 说明：`af0e352` 是生成本记录时的最新相关入库提交；本文件与 `evidence/ai/prompt-summary.json` 属于 t17 证据补充，尚未入库（由队长回写）。三轮的完整结构化数据、逐项证据路径见 `evidence/ai/prompt-summary.json`。
