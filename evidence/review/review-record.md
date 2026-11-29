# 工单闭环 PR 评审记录（人工检查单 + R1–R5）

- 任务：t10 [Q3] 代码评审；评审人：qa（独立验证，不参与实现）。
- 评审对象：`pr/work-order-loop`（head `36da9d5`）对 base `f83ce45` 的 diff，8 files / +1539 / −1；diff 全文 `diff.patch`，统计 `diff-stat.txt`，PR 重建描述 `pr-description.md`。
- 评审时间：2026-11-29 17:21–17:35（Asia/Shanghai）。
- 上下文（只读）：`c8481dd` 中的前端工单 UI（`WorkOrderDrawer.tsx`、`workOrderService.ts`、`WorkOrders.tsx`）、`docs/API.md`、契约 `docs/DESIGN_CONTRACT.md` §4.6/§5/§9。
- 结论：**不通过（needs revision）**。1 个 blocker（R1）、1 个 high（R2）、3 个 medium（R3–R5）；其中 R1 有可复现失败用例（`logs/repro-blockers.log`）。

## 1. 整体设计与影响面

| 维度 | 评价 |
|---|---|
| 分层 | 好：`domain/work_order.py` 纯 dataclass + 纯函数（不依赖 ORM/FastAPI），`api/work_orders.py` 只做取数/鉴权/事务/序列化，符合契约 §7“domain 不 import fastapi/sqlalchemy”。 |
| 状态机 | 主路径与契约一致（created→assigned→in_progress→closed；cancel 规则；due_at=+24h；复核/照片/关闭的状态门槛）；**关闭的归属与证据前置条件缺失**（R1）。 |
| 权限 | 大部分与 §5 一致（create/assign/review/photos/cancel/stats）；**close 越权**（R1）、**assign 角色伪造**（R2）。 |
| 事务 | 每个端点单次 `commit`，工单+预警同事务（close/cancel/create）；无行锁/乐观锁（R5）；照片落盘与 DB 非原子（R3）。 |
| 错误处理 | 领域错误→HTTP 码可工作但依赖中文文案子串（R4）；DB 约束错误（title 超长等）仍是 500。 |
| 证据/闭环 | 复核记录、前后照片、效果枚举、统计齐备；关闭不要求处置后照片（R1）使“处置后证据”可缺失。 |
| 测试 | PR 自带 23 用例全绿；缺 R1/R2/R3 的负向用例、无并发用例；API 覆盖率约 50%（见 §4，统计口径受限）。 |
| 兼容性 | 仅新增路由/表/模型，未改既有接口；`create_tables.py` 仅为 `create_all` 追加导入，幂等；无新增运行时依赖。 |
| 文档 | `docs/API.md`（docs 成员，本次 PR 外）与代码高度一致，并披露 D1（close 越权）/D5（total 语义）；但 PR 本身未改契约/文档，D1 仍是“知而不修”。 |
| 前端一致性 | 前端 `WorkOrderDrawer.tsx:124-139` 已按 `isAssignee || admin` 显示关闭按钮；后端未校验 → 前端只是展示层兜底，API 可绕过。 |

## 2. 检查单逐项核对

| # | 检查点 | 结论 | 证据/说明 |
|---|---|---|---|
| C1 | 状态枚举与中文标签齐全 | 通过 | `domain/work_order.py:14-47`；`to_dict` 输出 `status_label/risk_level_label`（`:241-269`） |
| C2 | `assign` 仅 created、仅 admin/expert、目标角色 operator/expert、due_at=+24h | 通过（领域层） | `domain:126-151`；API 目标角色校验在创建路径严格、在 assign 路径可被覆盖（R2） |
| C3 | `submit_review` 仅被指派人 + assigned + notes≥1 + sample_points≥1 + observed≥0 | 通过 | `domain:153-194`；API `_ensure_assignee` `work_orders.py:326,167-169` |
| C4 | `add_after_photo` 仅被指派人 + in_progress + URL 非空 | 通过（领域层） | `domain:196-206`；API 403/400 检查 `work_orders.py:354-358` |
| C5 | `close` 仅 in_progress + effectiveness 枚举 + **仅被指派人** + **review_record/photos_after 前置** | **不通过** | 缺归属与证据校验：`domain:208-226`、`work_orders.py:394-418`；复现失败（§4） |
| C6 | `cancel` 仅 admin + 原因非空 + 终态不可取消 | 通过 | `domain:228-239`、`work_orders.py:421-441` |
| C7 | 列表可见范围（user 仅自己；operator/expert `mine`） | 通过 | `work_orders.py:228-256` |
| C8 | 详情越权（user 访问他人） | 通过 | `_ensure_can_view` `:172-175`、`:269-279` |
| C9 | 指派权限（admin/expert）与目标合法性 | 部分通过 | 依赖正确；目标角色可被 `payload.assignee_role` 覆盖（R2） |
| C10 | 照片格式/大小/空文件/状态/归属 | 通过 | `work_orders.py:345-391`；测试覆盖 jpg/超限/txt/非指派人 |
| C11 | 照片与 DB 原子性、孤儿文件 | **不通过** | 先写盘后 `commit`，多文件部分失败无清理（R3） |
| C12 | 事务原子性（工单+预警） | 通过 | `create_order` 同 `commit`（`:220-224`）；`close/cancel` 同 `commit`（`:412-418,435-441`） |
| C13 | 并发安全（同一工单并发 assign/close） | **不通过** | 无 `SELECT ... FOR UPDATE`/条件更新，内存态校验后写回（R5） |
| C14 | 错误码契约（400/403/404 稳定） | 部分通过 | `_raise_error` 中文子串判定（R4）；404 由 `_get_order` 直接抛 |
| C15 | 领域错误类型 | 通过 | `WorkOrderError(ValueError)` + 中文消息（`domain:50-51`） |
| C16 | 响应模型/字段（含 alert_summary、时间 ISO、标签） | 通过 | `schemas/work_order.py:50-101`；`_payload` `:148-151` |
| C17 | 预警状态回写一致性 | **不通过** | 无条件写 `processing/closed/cancelled`（`:222,415,438`），可从终态预警再建单（R5） |
| C18 | 测试覆盖主路径与权限 | 通过（主路径） | 23 passed；`logs/pr-tests.log`（exit 0） |
| C19 | 测试覆盖 R1/R2/R3 负向与并发 | **不通过** | 现有用例只测“被指派人关闭成功”“无照片场景未测”“角色伪造未测”；见 §4 复现 |
| C20 | 文档一致性 | 部分通过 | `docs/API.md` 与实现一致并披露 D1/D5；PR 未同步契约/文档；`assignee_role` 覆盖风险未记录 |
| C21 | 代码风格/静态检查 | 通过（新代码） | flake8（120 列）新文件 0 告警；pylint 9.24/10；eslint 前端 0 error 0 warning；详见 `static-analysis.txt` |
| C22 | 无新增运行时依赖/无破坏性变更 | 通过 | diff 仅后端源码/测试；无 requirements 变更 |

## 3. 正式评审意见 R1–R5

### R1【blocker】关闭工单缺少“被指派人归属”与“处置后照片”前置条件
- 位置：
  - `backend/app/api/work_orders.py:394-418`（`close_order` 只有 `require_field_staff`，未调用 `_ensure_assignee`）；
  - `backend/app/domain/work_order.py:208-226`（`close()` 的 `actor` 参数完全未使用，仅校验状态与 effectiveness）。
- 问题：契约 §4.6 明确“`close`：仅被指派人在 `in_progress` 状态，且 `review_record` 非空、`photos_after` 至少 1 张”；实现允许任意 operator/expert（以及 admin）关闭，且不要求处置后照片。`review_record` 因状态门槛间接存在，但照片无任何门槛。`docs/API.md:511` 已把“未校验被指派人”列为已知差异 D1，属于“知而不修”。
- 影响（可复现，见 §4）：
  1. 任一 operator 可关闭其他操作员的工单，并把 `effectiveness/close_note` 写进闭环记录，责任归属失真；
  2. 无 `photos_after` 也能关闭，闭环的“处置后证据”可缺失，统计中的效果分布/完成率不可信；
  3. 前端 `WorkOrderDrawer.tsx:131-139` 已按 `isAssignee || admin` 隐藏按钮，但直接调 API 可绕过，前后端权限语义不一致。
- 建议改法：
  - `domain.WorkOrder.close()` 增加 `if _actor_id(actor) != self.assignee_id and _actor_role(actor) != ROLE_ADMIN: raise WorkOrderError("仅被指派人或管理员可以关闭工单")`（admin 是否豁免按契约 §5“被指派 operator/expert/admin”与前端现状确认）；
  - 增加 `if not self.review_record: raise WorkOrderError("缺少现场复核记录")`、`if not self.photos_after: raise WorkOrderError("请先上传处置后照片")`；
  - API 侧复用 `_ensure_assignee`（admin 例外时显式判断）；
  - 补负向用例：非指派人关闭→403、无照片关闭→400、admin 关闭的策略用例；同步更新 `docs/API.md` §9 D1（修复后删除该差异）。
- 证据：`logs/repro-blockers.log`（两个期望失败用例：非指派人关闭实际 200；无照片关闭实际 200）。

### R2【high】指派接口信任客户端 `assignee_role`，可把普通用户伪装成 operator/expert
- 位置：`backend/app/api/work_orders.py:296-298`。
  对比同 PR 创建路径 `:204-216`：创建时用 `target.role` 严格校验，指派时却 `payload.assignee_role or target.role or ROLE_OPERATOR`，且只校验角色名是否在 `(operator, expert)`，**不校验目标用户真实角色**。
- 问题：`PATCH /api/work-orders/{id}/assign` 的 `WorkOrderAssign.assignee_role`（`schemas/work_order.py:25`）由客户端控制；传入 `assignee_role="operator"` 可把 `role=user` 的农户指派为工单处置人，`assignee_name` 也可伪造（`:305`）。
- 影响（可复现，见 §4）：普通用户获得“被指派人”身份 → 可调用 review/photos（`_ensure_assignee` 比对 `assignee_id`）并写入处置证据；同时 `assignee_role` 入库为 operator，统计数据/前端展示失真。属于权限提升 + 数据完整性缺陷。
- 建议改法：
  - 删除 `payload.assignee_role` 的写覆盖（或仅允许与 `target.role` 相等，否则 400）；
  - `assignee_role = target.role if target.role in (ROLE_OPERATOR, ROLE_EXPERT) else 400`，与创建路径共用同一校验函数；
  - `assignee_name` 一律取 `target.username`，不接受客户端覆盖（如需展示名从用户档案取）；
  - Schema 把 `assignee_role` 改为 `Literal["operator","expert"] | None` 仅作一致性校验，不参与写库；补“farmer → 400”用例。
- 证据：`logs/repro-blockers.log`（期望 400 的用例实际 200，响应 `assignee_id=1, assignee_name="farmer", assignee_role="operator"`）。

### R3【medium】照片上传先落盘后入库、缺少整体校验与清理，多文件部分失败会留下孤儿文件
- 位置：`backend/app/api/work_orders.py:345-391`（循环内 `write_bytes` 在 `add_after_photo`/`commit` 之前；`:361-362` 提前 `mkdir`）。
- 问题：
  1. 第 1 个文件写盘成功后，第 2 个文件若格式/大小非法 → 抛 400，第 1 个文件已落盘但 `photos_after` 未提交，响应失败、文件残留且可通过静态 URL 访问；
  2. 文件数量无上限（`files: list[UploadFile]`），单请求可上传任意多个 5MB 文件，内存/磁盘可被放大；
  3. 仅按扩展名 + 客户端 `Content-Type` 判断图片（无法阻止伪装文件），静态挂载直出（`main.py` `/api/static`），内容嗅探风险；
  4. 先 `mkdir` 后校验，非法请求也会创建空目录。
- 影响：磁盘/DB 不一致与垃圾文件累积；部分成功对外语义不清；资源耗尽与内容类型风险（低但真实）。
- 建议改法：先校验全部文件（数量上限如 5 张 + 读入内存/临时文件），再统一写盘；`try/except/finally` 清理本请求新建文件；用 `PIL.Image.open(BytesIO(...)).verify()` 或 magic bytes 校验；`commit` 失败时删除已写文件；照片走鉴权下载端点（见 D7/AI-9）。
- 证据：代码路径 + `test_photo_upload_flow_and_validation` 只测单文件失败，无“多文件第二个失败”用例（检查单 C11/C19）。

### R4【medium】`WorkOrderError` → HTTP 状态码依赖中文消息子串，契约不稳定
- 位置：`backend/app/api/work_orders.py:48-57`。
- 问题：`if "状态" in message: 400; elif message.startswith("仅") or "无权" in message: 403; else 400`。状态码由中文文案决定：例如“仅已指派状态的工单可以提交复核”因含“状态”被映射 400（正确），但“仅被指派人可以提交现场复核”被映射 403（正确）是巧合；一旦文案调整（或增加“仅管理员可…状态…”类消息）状态码即漂移。`domain/WorkOrderError` 未携带机器可读错误类型。
- 影响：API 契约（§5：`WorkOrderError` 映射 400/403/404）不可稳定依赖；前端/测试以文案断言易碎；未来国际化不可行。
- 建议改法：定义 `WorkOrderPermissionError(WorkOrderError)`、`WorkOrderStateError(...)`、`WorkOrderValidationError(...)`（或 `code` 属性枚举），API 用 `except` 分支映射 403/400/422；文案只作 `detail`；补映射单测。
- 证据：代码阅读 + `test_assign_permissions_and_transitions` 等以中文子串断言（`tests/api/test_work_orders_api.py:93` 的 `仅待指派状态`、`:60` 的 `操作员或农技专家`）。

### R5【medium】预警状态回写无状态机约束、多工单/并发下会互相覆盖
- 位置：`backend/app/api/work_orders.py:222`（创建→`alert.status="processing"`）、`:412-418`（关闭→`closed`）、`:435-441`（取消→`cancelled`）；模型无唯一约束/行锁（`models/work_order.py:15-43`）。
- 问题：
  1. 可从 `closed/cancelled` 预警继续建单并把它改回 `processing`（`tests/api/test_work_orders_api.py:182-218`，其中 `:213-218` 显式覆盖“关闭后再建单”行为），预警生命周期可逆；
  2. 同一预警存在多个工单时，任一工单关闭/取消即把预警置为终态，其余工单仍在进行中，预警状态与工单事实不一致；
  3. 无 `SELECT ... FOR UPDATE` 或条件更新，并发两个 `close` 都通过内存态 `in_progress` 校验，后提交覆盖先提交（效果/关闭时间丢失）。
- 影响：统计（完成率、区域汇总的预警状态）与工单事实不一致；并发下审计记录被静默覆盖。
- 建议改法：
  - 明确预警状态机（`open → processing → closed`，是否允许 `cancelled`/回流需契约确认），创建/关闭/取消前校验；
  - 关闭预警前检查该 `alert_id` 下是否仍有非终态工单，或把预警状态改为“派生”而非回写；
  - `_get_order` 使用 `select(WorkOrder).where(id==...).with_for_update()`，或 `UPDATE ... WHERE status=:expected` 条件更新；补并发测试（两线程/两次请求）。
- 证据：`tests/api/test_work_orders_api.py:182-218` 的“关闭后再建单”行为；代码路径 `:222,412-418,435-441`；无锁（全文件无 `with_for_update`）。

## 4. 验证与复现（命令、退出码、结果）

| # | 命令 | 退出码 | 结果 | 日志 |
|---|---|---|---|---|
| 1 | `python -m pytest tests/domain/test_work_order.py tests/api/test_work_orders_api.py -q`（backend，yolov12 env） | 0 | 23 passed（11 domain + 12 API），7.53 s 级 | `logs/pr-tests.log` |
| 2 | 同一命令 + `--cov=app.domain.work_order --cov=app.api.work_orders` | 0 | domain 93%、api 50%、TOTAL 72%；API 统计受 TestClient 线程影响（两种 concurrency 配置结果相同），仅作参考 | `logs/pr-coverage.log` |
| 3 | `python -m pytest ..\evidence\review\repro\test_pr_blockers.py -p tests.api.conftest -q` | 1（期望） | 3 failed + 1 passed：R1（非指派人关闭 200）、R1（无照片关闭 200）、R2（farmer 伪装 operator 200）三个期望失败；正常关闭对照用例通过 | `logs/repro-blockers.log` |
| 4 | `git diff f83ce45..pr/work-order-loop` | 0 | 8 files / +1539 / −1 | `diff.patch`、`diff-stat.txt` |

> 复现用例位于 `evidence/review/repro/test_pr_blockers.py`，不修改业务源码；运行方式见文件头。注意：用例使用独立测试 schema，结束后 conftest 自动 DROP；上传的照片目录会被测试遗留，已在评审结束手动清理（`backend/app/static/disposal/` 由 `.gitignore:30` 忽略）。

## 5. 文档一致性抽查

- `docs/API.md`（docs 成员维护，非本 PR 文件）与实现逐项一致：角色表（`API.md:41-46`，其中 line 44 明确“关闭工单：代码未校验是否被指派人”）、工单字段/状态/错误码、`_raise_error` 规则（`API.md:475`）、`total=len(items)`（`API.md:17`，§9 D5）。
- PR 本身未更新契约/README/CHANGELOG；`docs/API.md` §9 D1 与契约 §4.6 冲突仍未解决 → R1 不能以“文档已披露”关闭，需修代码或走契约变更（队长/文档决策）。
- `assignee_role` 覆盖风险未在 `docs/API.md:369-377` 披露（只写“可选；缺省取目标用户 role”）→ R2 修复后需补文档。

## 6. 结论

- 设计分层清晰、主状态机与测试基线达标，可作为工单闭环的基础版本；
- 但 R1（关闭越权+证据门槛缺失）属于契约明确条款的 blocker，R2（角色伪造）属于权限提升，必须在合并前修复；R3–R5 建议同批修复或至少登记为已知问题并给出版本计划。
- 给出处置建议：t11 [B4] 修复 R1、R2，并为 R3/R4/R5 至少补负向测试/最小防护；修复后由 QA 复审（可用本文件的复现用例作为回归门槛）。
