# PR 描述：工单闭环（检测—处置—反馈）后端切片

> 说明：作者未提供 PR 描述模板（commit 仅一行标题）；本文件由 QA 依据 base/head diff、契约 §4.6/§5 与仓库文档重建，用于评审记录，不改变代码。仓库无 GitHub PR 对象，分支 `pr/work-order-loop` 为本地分支。

## 1. 基本信息

| 项 | 值 |
|---|---|
| 分支 | `pr/work-order-loop` |
| head | `36da9d5` feat(backend): 检测-处置-反馈工单闭环 API 与状态机 |
| base | `f83ce45` feat(backend): 知识库、风险评分与处置建议领域模型及 API |
| diff 规模 | 8 files，+1539 / −1（源码 1,022 行 + 测试 517 行） |
| 对应契约 | §4.6 工单状态机、§4.4 角色投影（admin_notes 引用统计）、§5 API 表（工单 9 个端点）、§8 证据要求 |
| 关联任务 | t2 [B1] 后端领域与 API；t3 [F1] 前端工单 UI（c8481dd，非本 diff） |
| 评审任务 | t10 [Q3]；修复任务 t11 [B4] |

## 2. 变更内容（作者意图）

1. **领域层** `app/domain/work_order.py`（419 行）
   - 纯函数/纯 dataclass 状态机：`created → assigned → in_progress → closed`，`created/assigned/in_progress → cancelled`。
   - 规则校验：`assign`（仅 admin/expert，目标角色 operator/expert，due_at=+24h）、`submit_review`（仅被指派人、assigned 状态、notes/采样点/观测数）、`add_after_photo`（仅被指派人、in_progress）、`close`（in_progress、效果枚举）、`cancel`（仅 admin、原因非空）。
   - `compute_stats`：完成率、平均关闭时长、效果分布、逾期、重复预警（同地块+同害虫 7 天内 ≥2 次）。
2. **API 层** `app/api/work_orders.py`（441 行）
   - 9 个端点：创建、列表、统计、详情、指派、复核、照片上传、关闭、取消。
   - 权限：创建/统计/关闭/复核/照片 `require_field_staff`；指派 `require_expert`；取消 `require_admin`；列表/详情 `require_user`。
   - 照片：`jpg/jpeg/png/webp` + Content-Type + ≤5MB，落盘 `backend/app/static/disposal/<order_id>/`，URL 追加到 `photos_after`。
   - 副作用：创建工单把关联预警置 `processing`；关闭置 `closed`；取消置 `cancelled`。
3. **持久层** `app/models/work_order.py`：新表 `work_orders`（UUID 主键、risk_alerts/users 外键、JSONB 复核记录与照片、timestamptz）；`create_tables.py` 显式导入以参与 `create_all`。
4. **Schema** `app/schemas/work_order.py`：Create/Assign/Review/Close/Cancel/Read/List/Stats 共 8 个模型。
5. **接线** `app/api/router.py`：注册 `/api/knowledge`、`/api/risk`、`/api/work-orders`。
6. **测试**：领域 11 个 + API 12 个用例；覆盖创建/指派/复核/照片/关闭/取消/统计/权限/404/状态错误。

## 3. 接口清单（对照契约 §5）

| 方法 | 路径 | 实现权限 | 契约权限 | 备注 |
|---|---|---|---|---|
| POST | `/api/work-orders` | admin/operator/expert | admin/expert/operator | operator 带 assignee 会被领域拒绝（403） |
| GET | `/api/work-orders` | 登录（user 仅自己） | 登录 | `mine` 仅 operator/expert 生效 |
| GET | `/api/work-orders/stats` | admin/operator/expert | operator/expert/admin | — |
| GET | `/api/work-orders/{id}` | 登录（user 仅自己） | 登录 | 含 `alert_summary` |
| PATCH | `/api/work-orders/{id}/assign` | admin/expert | admin/expert | — |
| POST | `/api/work-orders/{id}/review` | 被指派人 | 被指派 operator/expert | — |
| POST | `/api/work-orders/{id}/photos` | 被指派人 | 被指派 operator/expert | — |
| POST | `/api/work-orders/{id}/close` | **任意 field staff** | **被指派 operator/expert/admin** | 见 R1（越权） |
| POST | `/api/work-orders/{id}/cancel` | admin | admin | — |

## 4. 作者提供的验证（commit/任务输出转述）

- `pytest tests/domain/test_work_order.py tests/api/test_work_orders_api.py`：23 passed（本次 QA 复跑一致，见 `logs/pr-tests.log`，exit 0）。
- 项目整体测试（B1 任务报告）：96 passed / 1 skipped；`app/domain` 覆盖率 92.88%。
- 本 PR 未包含：前端 UI、文档更新、DB migration（仅 `create_all` 幂等建表）、契约外接口。

## 5. 评审关注点（对应任务书检查单）

1. 状态机是否与契约 §4.6 完全一致（关闭前置条件、被指派人归属）。
2. 权限与归属：角色依赖、越权读取/写入、指派目标角色校验。
3. 事务与一致性：多表写入（工单+预警）原子性、并发状态竞争、照片落盘与 DB 的一致性。
4. 错误处理：领域错误 → HTTP 码映射的稳定性；5xx 兜底。
5. 证据要求：复核记录、处置前后照片、效果枚举、关闭门槛。
6. 测试充分性：越权/前置条件/部分失败/并发是否有负向用例。
7. 文档一致性：`docs/API.md`（docs 成员维护，非本 PR 文件）与代码是否一致、差异是否披露。

## 6. 已知风险/背景（非本 PR 引入，但影响评审判断）

- `docs/API.md` 已记录“已知实现差异”：D1 关闭工单未校验被指派人（`API.md:511`）、D5 列表 `total=len(items)`（`API.md:515`）——说明作者/文档侧已知 D1，但契约未修订。
- 前端工单 UI 在 `c8481dd`，其关闭按钮已按“被指派人或 admin”渲染（`WorkOrderDrawer.tsx:124-139`：`canClose = (isAssignee || role === 'admin') && status === 'in_progress'`），与后端“任意 field staff 可关闭”不一致——前端只做了展示层兜底，直接调 API 仍可越权；后端修复时应与前端语义对齐（被指派人或 admin）。
