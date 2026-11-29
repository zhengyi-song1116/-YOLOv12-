# R1–R5 复审记录（t15 [Q4]）

- 复审人：qa（未参与修复实现，独立复核）。
- 复审对象：`evidence/review/review-record.md`（t10/Q3 原意见）+ `evidence/review/fix-log.md`（t11/B4 修复记录）+ 当前 HEAD `8ec13e6` 源码。
- 复审时间：2026-11-29 18:36–18:44（Asia/Shanghai）。
- 结论：**R1–R5 全部关闭；复审后未发现新的 blocker/high；PR 评审复审通过**。原 5 条意见（1 blocker + 1 high + 3 medium）全部有代码位置、行为与测试证据闭环；复审后遗留缺陷数 = **0**（按原 R1–R5 口径），另有 1 条低风险观察（见 §3）。

## 1. 逐条复审（原意见 → 修复 → 独立证据 → 结论）

### R1【blocker】关闭工单缺少被指派人归属与处置后证据 → 已关闭

| 项 | 内容 |
|---|---|
| 原问题 | `close_order` 仅 `require_field_staff`；`domain.WorkOrder.close()` 的 `actor` 未使用；不校验 `review_record` / `photos_after`。非指派人、无照片均可关闭（Q3 复现：200/200）。 |
| 修复位置 | `backend/app/domain/work_order.py:260-287`：先校验 `status==in_progress`，再校验“被指派人或 admin”，再校验 `review_record` 非空、`photos_after≥1`，最后校验效果枚举；`backend/app/api/work_orders.py:489-519`：`_get_order(for_update=True)` + `_ensure_assignee(allow_admin=True)`，领域层二次校验。 |
| 独立验证 | 源码逐行核对（见上）；`evidence/review/repro/test_pr_blockers.py::test_pr_r1_close_by_non_assignee_should_be_forbidden` 与 `::test_pr_r1_close_without_photo_should_be_rejected` 由 Q3 的失败转为通过；`tests/api/test_work_orders_api.py::test_close_requires_assignee_and_after_photo`、`tests/domain/test_work_order.py::test_close_requires_assignee_or_admin_and_evidence` 覆盖 403/400/admin 例外。 |
| 复审结论 | **关闭**。行为与契约 §4.6/§5 及 docs/API.md 冻结清单一致（close=被指派或 admin+复核+照片）。 |

### R2【high】指派信任客户端角色，可权限提升 → 已关闭

| 项 | 内容 |
|---|---|
| 原问题 | `assignee_role = payload.assignee_role or target.role or ROLE_OPERATOR`，不校验目标真实角色；实测 farmer(1)+`assignee_role=operator` 指派成功（200）。 |
| 修复位置 | `backend/app/api/work_orders.py:203-206` 新增 `_staff_role`（只接受 DB 中真实 operator/expert）；`:350-384` 指派：目标不存在 400、真实角色非 operator/expert 400、客户端 `assignee_role` 仅一致性校验（不一致 400）、`assignee_name` 忽略并取 `target.username`；`:245-293` 创建路径复用同一校验。 |
| 独立验证 | Q3 复现 `test_pr_r2_assign_role_spoof_should_be_rejected` 通过；`tests/api/test_work_orders_api.py::test_assign_rejects_role_spoof_and_ignores_client_name` 覆盖 farmer 伪装 400、专家角色不一致 400、伪造姓名被忽略。 |
| 复审结论 | **关闭**。 |

### R3【medium】照片上传非原子、孤儿文件、数量/类型校验 → 已关闭

| 项 | 内容 |
|---|---|
| 原问题 | 循环内先写盘后 `add_after_photo`/`commit`；多文件第二个失败会留孤儿文件；无数量上限；仅扩展名+客户端 MIME。 |
| 修复位置 | `backend/app/api/work_orders.py:43-52`（≤5 张、magic 前缀）、`:220-235`（`_photo_magic_ok`/`_cleanup_uploads`）、`:416-486`（先校验全部文件数量/大小/扩展名/MIME/magic，全部通过后统一落盘；`domain.WorkOrderError`/其他异常 rollback + 清理；`committed` 标记避免误删）。 |
| 独立验证 | `tests/api/test_work_orders_api.py::test_photo_upload_multi_file_is_atomic`（第 2 张非法→400 且目录不存在、6 张→400、2 张合法→200）；`test_photo_upload_flow_and_validation` 新增“伪装扩展名→400”；复审运行工单相关 **31 passed**。 |
| 复审结论 | **关闭**。 |

### R4【medium】错误码依赖中文子串 → 已关闭

| 项 | 内容 |
|---|---|
| 原问题 | `_raise_error` 用“状态/仅/无权”子串决定 400/403。 |
| 修复位置 | `backend/app/domain/work_order.py:56-82`：`WorkOrderError.http_status/code` + `WorkOrderPermissionError(403)`、`WorkOrderStateError(400)`、`WorkOrderValidationError(400)`；`backend/app/api/work_orders.py:55-58`：`status_code = getattr(exc, "http_status", 400)`，删除中文子串判断；文案保留。 |
| 独立验证 | 领域/API 既有 403/400 用例全绿；`tests/domain/test_work_order.py::test_work_order_error_is_value_error` 校验子类与状态码；复审无依赖中文的映射逻辑残留（grep `"状态" in` 等无命中）。 |
| 复审结论 | **关闭**。 |

### R5【medium】预警状态回写/并发保护 → 已关闭

| 项 | 内容 |
|---|---|
| 原问题 | create/close/cancel 无条件写 alert.status；可从终态预警建单；多工单互相覆盖；无行锁。 |
| 修复位置 | `backend/app/domain/work_order.py:84-101` `derive_alert_status`（非终态优先→closed→cancelled→open）；`backend/app/api/work_orders.py:155-186` `_get_order/_get_alert(for_update=True)`；`:209-217` `_refresh_alert_status`（flush 后按全部工单重算）；`:254-258` 终态预警拒绝建单 400；`:489-519/:522-542` close/cancel 重算预警状态；模型注释补充生命周期。 |
| 独立验证 | `tests/api/test_work_orders_api.py::test_alert_status_only_terminal_when_all_orders_terminal`、`test_cancel_alert_status_and_terminal_guard`、`test_concurrent_close_only_one_succeeds`、`test_close_order_and_effectiveness`（终态建单 400）、`test_work_order_stats` 均通过；复审工单相关 31 passed。 |
| 复审结论 | **关闭**。 |

## 2. 复审执行的命令与结果（原始日志）

| # | 命令（cwd=`backend`） | 退出码 | 结果 | 日志 |
|---|---|---|---|---|
| 1 | `python -m pytest ..\evidence\review\repro\test_pr_blockers.py -p tests.api.conftest` | 0 | **4 passed**（Q3 三项缺陷门槛全部转通过 + 正常关闭对照） | `evidence/acceptance/rereview-repro.log` |
| 2 | `python -m pytest tests/domain/test_work_order.py tests/api/test_work_orders_api.py` | 0 | **31 passed**（14 domain + 17 API） | `evidence/acceptance/rereview-workorder-tests.log` |
| 3 | `python -m pytest tests`（全量，含 test_defects） | 0 | **122 passed, 1 skipped, 16 warnings in 71.76s** | `evidence/acceptance/backend-tests.log` |
| 4 | 覆盖率（同 #3） | 0 | `app/domain/work_order.py` **94%**、`app/api/work_orders.py` 48%（TestClient 线程统计口径）、全量 69%（1786/2592） | `evidence/acceptance/backend-tests.log`、`coverage-final.json` |

## 3. 复审后缺陷统计与残留观察

- 原意见 5 条：**blocker 0、high 0、medium 0 未关闭**（5/5 关闭）。
- 复审新发现 blocker/high：**0**。
- 低风险观察（不阻塞，不计入缺陷数）：
  1. `upload_photos` 在 `commit()` 成功后若 `session.refresh(row)` 抛错会返回 500，此时文件与 DB 已提交（`committed=True` 不清理）；概率极低，建议后续用 `try` 包住 refresh 或忽略 refresh 失败返回。
  2. 指派目标不存在由 404 改为 400 属契约冻结后的行为变化，docs/API.md 已同步；旧客户端若依赖 404 需注意（无外部客户端，影响可忽略）。
- 结论：**R1–R5 复审通过**；Q3 原结论 `needs revision` 已在 B4 修复后满足合并条件（以 t15 验收为准）。

## 4. 与 t10 三方对比数据的关系

- `evidence/review/comparison.md` 的三方对比统计是**评审时点**（B4 修复前）的数据：人工 5 条（1 blocker/1 high/3 medium）、AI 9 条（7 有效/2 误报）、静态 143 原始告警仅 1 条高价值信号；三方共同命中 Q1（关闭归属）。
- 复审后上述 5 条人工意见全部关闭，**复审后未关闭缺陷 = 0**；AI 的 2 条误报仍维持误报判定（AI-7 业务规则未禁止、AI-8 无枚举前提）；报告表 17/表 18 若填“审查意见数/重合度”，应使用评审时点口径并注明“5 条均已修复”。
