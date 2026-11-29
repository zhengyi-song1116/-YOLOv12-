# B4 评审意见修复记录（R1–R5）

- 任务：t11 [B4]；执行人：backend；attempt：1
- 评审来源：`evidence/review/review-record.md`（t10/Q3，结论 needs revision）
- 修复时间：2026-11-29 17:35–17:50（Asia/Shanghai）
- 修复对象：`backend/app/domain/work_order.py`、`backend/app/api/work_orders.py`、`backend/app/schemas/work_order.py`、`backend/app/models/risk_alert.py`、`backend/tests/domain/test_work_order.py`、`backend/tests/api/test_work_orders_api.py`
- 回归门槛：`evidence/review/repro/test_pr_blockers.py`（Q3 提供）+ 全量 backend tests

## 0. 结论摘要

| 意见 | 级别 | 状态 | 关键验证 |
|---|---|---|---|
| R1 关闭工单缺少归属与处置后证据校验 | blocker | 已修复 | 复现用例 2 项由失败转通过；新增 403/400/admin 用例 |
| R2 指派信任客户端角色，可权限提升 | high | 已修复 | farmer 伪装 400；角色不一致 400；姓名取真实用户 |
| R3 照片先落盘后入库、无清理/数量/类型校验 | medium | 已修复 | 全部校验后统一落盘；失败回滚清理；≤5 张、magic 校验 |
| R4 错误码依赖中文消息子串 | medium | 已修复 | `WorkOrderPermissionError`→403、`StateError/ValidationError`→400 |
| R5 预警状态回写无状态机/并发保护 | medium | 已修复 | 行锁 + 按工单集合推导；多工单/并发/终态建单用例 |

Q3 复现脚本（修复后）：**4 passed**（原 3 项 blocker/high 期望失败全部转通过，正常关闭对照仍通过）。

> 复审口径：B4 自测已通过 Q3 提供的全部复现门槛与工单相关 31 项测试；正式“复审通过”由 Q3/QA 在 t13 前独立确认（B4 不自我审批）。

---

## R1【blocker】关闭工单必须校验归属、复核记录与处置后照片

### 修改位置
- `backend/app/domain/work_order.py:258-285`：`WorkOrder.close()` 现在依次校验：
  1. `status == in_progress`（否则 `WorkOrderStateError`→400）；
  2. `actor` 为被指派人，或 `role == admin`（否则 `WorkOrderPermissionError`→403）；
  3. `review_record` 非空（否则 `WorkOrderValidationError`→400“缺少现场复核记录”）；
  4. `photos_after` 至少 1 张（否则 400“请先上传处置后照片”）；
  5. `effectiveness ∈ improved/unchanged/worse`。
- `backend/app/api/work_orders.py:189-201`：`_ensure_assignee(... allow_admin=True, message="仅被指派人或管理员可以关闭工单")`，close 端点先做 API 层归属拦截。
- `backend/app/api/work_orders.py:486-516`：`close_order` 使用 `_get_order(..., for_update=True)` + `_ensure_assignee`，领域层再校验证据；异常经 `_raise_error` 映射 403/400。

### 新增/修改测试
- `backend/tests/domain/test_work_order.py::test_close_requires_assignee_or_admin_and_evidence`：非被指派人 403；无照片 400；缺复核记录 400；admin 可关闭但仍需证据。
- `backend/tests/api/test_work_orders_api.py::test_close_requires_assignee_and_after_photo`：无照片 400、非被指派人 403、admin 关闭 200。
- `backend/tests/api/test_work_orders_api.py::test_close_order_and_effectiveness`：补充“终态预警不可再建单”和 admin 状态门槛。
- `backend/tests/domain/test_work_order.py::test_close_success_and_effectiveness_validation`、`test_compute_stats`：关闭前先上传处置后照片。
- Q3 回归：`evidence/review/repro/test_pr_blockers.py` 的 `test_pr_r1_close_by_non_assignee_should_be_forbidden`、`test_pr_r1_close_without_photo_should_be_rejected` 由失败转通过。

### 验证
```powershell
cd backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
& "D:\anaconda\envs\yolov12\python.exe" -m pytest ..\evidence\review\repro\test_pr_blockers.py -p tests.api.conftest
```
退出码 **0**，**4 passed**（`evidence/review/logs/b4-repro.log`）。

---

## R2【high】指派不得信任客户端 assignee_role / assignee_name

### 修改位置
- `backend/app/api/work_orders.py:203-207`：新增 `_staff_role(user)`，只接受数据库 `User.role` 为 operator/expert。
- `backend/app/api/work_orders.py:351-381`：`assign_order`：
  - `assignee_id` 不存在 → **400**“指派用户不存在”；
  - `target.role` 非 operator/expert → 400；
  - 客户端 `assignee_role` 仅做一致性校验，不一致 → 400；
  - `assignee_name` 不再写库，统一取 `target.username`。
- `backend/app/api/work_orders.py:245-293`：创建工单路径复用 `_staff_role`，与指派路径一致。
- `backend/app/schemas/work_order.py`：补充 `WorkOrderAssign` 字段语义（角色仅校验、姓名忽略）。

### 新增/修改测试
- `backend/tests/api/test_work_orders_api.py::test_assign_rejects_role_spoof_and_ignores_client_name`：
  - farmer(id=1) + `assignee_role="operator"` → 400；
  - expert(id=3) + `assignee_role="operator"` → 400（真实角色不一致）；
  - operator(id=2) + `assignee_name="伪造姓名"` → 200 且 `assignee_name == "operator"`。
- `test_assign_permissions_and_transitions`：不存在用户改为 400（按评审要求）。
- Q3 回归：`test_pr_r2_assign_role_spoof_should_be_rejected` 由失败转通过。

### 验证
同上 repro 命令，`test_pr_r2_...` 通过；`b4-targeted.log` 中 API 工单用例全绿。

---

## R3【medium】照片上传原子性、数量/大小/类型与孤儿文件

### 修改位置
- `backend/app/api/work_orders.py:43-52`：新增 `_MAX_PHOTOS_PER_REQUEST = 5`、`_MAGIC_PREFIXES`（JPG/PNG 文件头）。
- `backend/app/api/work_orders.py:220-241`：新增 `_photo_magic_ok`（含 WebP RIFF/WEBP 校验）、`_cleanup_uploads`（删除本请求已写文件并清理空目录）。
- `backend/app/api/work_orders.py:416-483`：`upload_photos` 重写为：
  1. 先校验数量（≤5）、状态、归属；
  2. 读取并校验**全部**文件（扩展名、Content-Type、非空、单张 ≤5MB、magic bytes）；
  3. 全部通过后才 `mkdir`/写盘；
  4. 写盘、`add_after_photo`、`commit` 任一失败：`rollback` + 删除本请求已写文件；
  5. `committed` 标记避免 commit 成功后的 refresh 异常误删已入库文件。
- 不再出现“先落盘后校验”的部分成功路径。

### 新增测试
- `backend/tests/api/test_work_orders_api.py::test_photo_upload_multi_file_is_atomic`：
  - 第 2 个文件非法（txt）→ 400 且目录不存在（无孤儿文件）；
  - 6 张 → 400“最多上传”；
  - 2 张合法 jpg/png → 200，落盘 2 个文件。
- `test_photo_upload_flow_and_validation` 新增“`.jpg` 但内容非图片 → 400 格式不匹配”。
- 原有 `txt`、>5MB、非指派人、复核前上传用例保持通过。

### 验证
`b4-targeted.log`：31 passed；`test_photo_upload_multi_file_is_atomic` 包含在 `test_work_orders_api.py` 中。

---

## R4【medium】错误码不再依赖中文消息子串

### 修改位置
- `backend/app/domain/work_order.py:56-82`：新增异常层级与传统状态码：
  - `WorkOrderError`（base，`http_status=400, code="validation"`）
  - `WorkOrderPermissionError`（403/permission）
  - `WorkOrderStateError`（400/state）
  - `WorkOrderValidationError`（400/validation）
- 领域层全部 `raise WorkOrderError` 替换为具体子类（assign/review/photo/close/cancel/create）。
- `backend/app/api/work_orders.py:55-58`：`_raise_error` 改为读取 `exc.http_status`，删除“状态/仅/无权”中文子串判断。
- 保持既有中文 `detail` 文案不变，前端/测试可继续展示。

### 新增测试
- `backend/tests/domain/test_work_order.py::test_work_order_error_is_value_error`：校验子类关系与 `http_status`。
- 既有 API 用例继续断言 403/400（`b4-targeted.log` 31 passed）。

---

## R5【medium】预警状态机、多工单与并发保护

### 修改位置
- `backend/app/domain/work_order.py:14-24,84-105`：新增预警状态常量与 `derive_alert_status(order_statuses)`：
  - 任一 created/assigned/in_progress → processing；
  - 否则有 closed → closed；
  - 否则有 cancelled → cancelled；
  - 无工单 → open。
- `backend/app/api/work_orders.py:155-171`：`_get_order(..., for_update=True)` 使用 `SELECT ... FOR UPDATE`，assign/review/photos/close/cancel 均加行锁。
- `backend/app/api/work_orders.py:173-187`：`_get_alert(..., for_update=True)` 对创建/关闭/取消的预警行加锁。
- `backend/app/api/work_orders.py:209-217`：`_refresh_alert_status` 先 `flush` 再按该预警全部工单状态重算，避免多工单互相覆盖。
- `backend/app/api/work_orders.py:245-293`：创建工单锁预警行；`closed/cancelled` 终态预警拒绝建单（400）。
- `backend/app/api/work_orders.py:486-539`：close/cancel 后按工单集合推导预警状态，不再无条件写终态。
- `backend/app/models/risk_alert.py`：补充状态生命周期注释。

### 新增测试
- `backend/tests/domain/test_work_order.py::test_derive_alert_status_state_machine`：open/processing/closed/cancelled 组合。
- `backend/tests/api/test_work_orders_api.py::test_alert_status_only_terminal_when_all_orders_terminal`：两工单关闭第一单仍 processing，关闭第二单才 closed。
- `test_cancel_alert_status_and_terminal_guard`：取消一单仍 processing，全部取消 → cancelled，终态拒绝建单。
- `test_concurrent_close_only_one_succeeds`：两个 operator 并发关闭；行锁下 `[200, 400]`，防止静默覆盖。
- `test_close_order_and_effectiveness`：终态预警 create → 400。
- `test_work_order_stats`：同预警多工单时统计 total/closed/completion_rate 正确，预警不会因单次关闭误置终态。

### 验证
`b4-targeted.log` 31 passed；并发用例在实际 PostgreSQL 测试 schema 下通过。

---

## 1. 验证命令与结果

| # | 命令（cwd=`backend`） | 退出码 | 结果 | 日志 |
|---|---|---|---|---|
| 1 | `pytest ..\evidence\review\repro\test_pr_blockers.py -p tests.api.conftest` | 0 | **4 passed**（7.20s，Q3 复现门槛） | `logs/b4-repro.log` |
| 2 | `pytest tests/domain/test_work_order.py tests/api/test_work_orders_api.py` | 0 | **31 passed**（33.69s；14 domain + 17 API） | `logs/b4-targeted.log` |
| 3 | `pytest tests --ignore=tests/test_defects.py` | 0 | **112 passed, 1 skipped**（48.54s） | `logs/b4-tests-no-defects.log` |
| 4 | `pytest tests`（含 QA 的 `test_defects.py`） | 1 | 6 failed, 114 passed, 1 skipped（55.49s）；失败全部为 t8/Q2 的 D1–D3 用例，属 B3 未完成的视频重构缺陷，见下节 | `logs/b4-full-suite.log` |
| 5 | `pytest tests --ignore=tests/test_defects.py --cov=app --cov-report=term-missing --cov-report=json:../evidence/review/coverage-b4.json` | 0 | 112 passed, 1 skipped（56.05s）；`app/domain/work_order.py` **94%**，`app/api/work_orders.py` 48%（TestClient 异步线程统计口径，见 t2 证据说明） | `logs/b4-coverage.log`、`coverage-b4.json` |
| 6 | `python -m compileall -q app/api/work_orders.py app/domain/work_order.py app/schemas/work_order.py app/models/risk_alert.py tests/...` | 0 | 编译通过 | `logs/b4-compile.log` |

### 关于全量 tests 的 6 个失败（非本任务范围）

`tests/test_defects.py` 由 t8/Q2 于本任务进行中新增（mtime 17:34），断言 t7/B2 按实验要求保留的 D1/D2/D3 未修复缺陷应被 B3 修复；当前 B3 尚未落地，因此：

```
FAILED tests/test_defects.py::test_d1_60fps_timestamp_uses_frame_index
FAILED tests/test_defects.py::test_d1_60fps_progress_uses_frame_index
FAILED tests/test_defects.py::test_d2_exception_path_releases_capture_and_writer
FAILED tests/test_defects.py::test_d3_zero_fps_should_not_divide_by_zero
FAILED tests/test_defects.py::test_d3_zero_frame_count_progress_should_be_zero
FAILED tests/test_defects.py::test_d3_metadata_from_capture_with_zero_fps_and_frames
6 failed, 114 passed, 1 skipped
```

这 6 项全部位于 `app/services/video_pipeline.py`（D1/D3）与 `VideoProcessingSession.release`（D2），与本任务修改的 work_order/domain/API 无关；B4 未修改这些文件。除该文件外，backend 全量 **112 passed / 1 skipped**，既有接口未破坏。

## 2. 文档同步（D2）

B4 未改 `docs/**`（归属 docs 成员）。docs 已按工作树同步 `docs/API.md`/`ARCHITECTURE.md`；最终公开行为清单见下，供 D2/t13 收口：

- `close`：被指派 operator/expert 或 admin；in_progress；review_record 非空；photos_after≥1；effectiveness 枚举；错误 403（归属）/400（状态/证据/效果）。
- `assign`：目标用户真实 role 必须 operator/expert（否 400）；不存在 400；客户端 `assignee_role` 仅一致性校验、`assignee_name` 忽略。
- `photos`：≤5 张/请求、单张 ≤5MB、jpg/png/webp + magic bytes；先全量校验后落盘，失败回滚清理；非指派人 403。
- `create`：closed/cancelled 预警拒绝建单（400）；open/processing 可建。
- `alert.status`：open→processing→closed/cancelled；按全部工单推导，非终态优先；close/cancel 行锁 + 重算。
- 错误码：`WorkOrderPermissionError`→403，`WorkOrderStateError/ValidationError`→400（不再解析中文文案）。
- 行锁：assign/review/photos/close/cancel 使用 `SELECT ... FOR UPDATE`；create/close/cancel 对预警行加锁。

## 3. 变更文件

- `backend/app/domain/work_order.py`
- `backend/app/api/work_orders.py`
- `backend/app/schemas/work_order.py`
- `backend/app/models/risk_alert.py`
- `backend/tests/domain/test_work_order.py`
- `backend/tests/api/test_work_orders_api.py`
- `evidence/review/fix-log.md`、`evidence/review/logs/b4-*.log`、`evidence/review/coverage-b4.json`

未修改 `tests/test_defects.py`、`backend/app/services/video*.py`、`backend/ultralytics/**`、前端或 docs 文件。
