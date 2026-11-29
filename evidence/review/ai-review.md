# AI 独立审查记录（工单闭环 PR）

- 任务：t10 [Q3]；会话成员：qa。
- 时间：2026-11-29 17:26–17:27（Asia/Shanghai）。
- 输入：`evidence/review/diff.patch`（`git diff f83ce45..36da9d5`，8 files，+1539/−1，60,947 B）。审查时**未**读取 `review-record.md`、`static-analysis.txt`，也**未**使用人工检查单。
- 输出：本文件（仅供 `comparison.md` 做三方对比使用，不代表最终人工结论）。

## 0. 执行方式与限制（如实记录）

1. 任务书要求“用 subagent 对 diff 独立审查”。本会话是 AgentTeams 的成员会话，subagent 委托深度为 0；实际尝试 `workflow` 的 `agent()` 时报错：
   `WorkflowError: agent() could not start a child: Error: AgentTeams member delegation limit (0) reached; report to the captain instead of spawning another agent`
   因此无法真正派生独立子代理。
2. 退而采用**单会话盲审**：只把 `diff.patch` 作为审查输入，先于人工核对表与静态分析结论落笔。但同一会话此前已运行过 PR 自带测试与 pylint/flake8/eslint（见 `logs/` 时间戳），所以严格意义上不是“隔离环境”的独立审查，报告引用时须保留该限制说明。
3. AI 审查只覆盖 diff 可见的 8 个后端文件；前端工单 UI（`WorkOrderDrawer.tsx`/`workOrderService.ts`，位于 `c8481dd`）不在 diff 中，未审。
4. 行号为新增文件在 head 版本中的行号（`work_orders.py`/`domain/work_order.py` 等），由 diff 行号换算并用 `read` 工具核对。

## 1. AI 审查发现（按严重度排序）

| ID | 级别 | 位置 | 问题 | 影响 | 建议改法 |
|---|---|---|---|---|---|
| AI-1 | blocker | `backend/app/api/work_orders.py:394-418`；`backend/app/domain/work_order.py:208-226` | 关闭工单路径既未调用 `_ensure_assignee`，`domain.WorkOrder.close()` 也完全不使用 `actor` 参数（仅校验状态与效果值），任何通过 `require_field_staff` 的 operator/expert/admin 都能关闭任意 `in_progress` 工单 | 与契约 §4.6“仅被指派人可关闭”直接冲突；越权可关闭他人工单并写入处置效果，闭环证据被非责任人篡改 | `close()` 内增加 `actor.id == assignee_id` 校验（admin 是否豁免需契约确认），API 侧同时调用 `_ensure_assignee`；补越权回归测试 |
| AI-2 | high | `backend/app/domain/work_order.py:217-225`；`backend/app/api/work_orders.py:402-410` | 关闭前未校验 `review_record` 非空与 `photos_after >= 1`；`close()` 只检查 `status == in_progress` 和 effect 枚举 | 契约 §4.6 要求“关闭前必须有复核记录且至少 1 张处置后照片”；当前可无照片关闭，闭环缺少“处置后”证据 | 在领域层增加 `if not self.review_record or not self.photos_after: raise WorkOrderError(...)`；API 测试补“无照片关闭应 400” |
| AI-3 | high | `backend/app/api/work_orders.py:296-298` | `assignee_role = payload.assignee_role or target.role or ROLE_OPERATOR`：优先信任客户端传入的 `assignee_role`，未校验目标用户真实 `role`；同一 PR 的创建路径（`:208-210`）却严格校验 `target.role` | 可把 `role=user` 的普通用户指派为 operator/expert，获得“被指派人”身份去复核/上传/关闭，权限提升；`assignee_name` 同理可由客户端伪造 | 删除 `payload.assignee_role` 的覆盖语义（或仅允许与 `target.role` 一致）；统一用目标用户真实角色校验；`assignee_name` 取 `target.username` |
| AI-4 | medium | `backend/app/api/work_orders.py:361-381` | 多文件上传时**先写盘**再逐条 `add_after_photo`，最后 `commit`；任一文件校验失败/DB 失败会留下已写文件与未入库 URL，且无清理 | 磁盘与 DB 不一致、孤儿文件堆积；部分成功语义不明确（响应 400 但已有文件可访问） | 先完成全部文件校验（含读入内存/临时目录），再统一写盘并 commit；异常 `finally` 清理本请求新建文件；或改为“临时目录→commit 后 rename” |
| AI-5 | medium | `backend/app/api/work_orders.py:48-57` | `_raise_error` 以中文消息子串（含“状态” → 400；以“仅”开头或含“无权” → 403）映射 HTTP 码 | 文案一改就改变 API 契约（例如“仅被指派人…”是 403，但“仅已指派状态…”含“状态”变 400）；客户端难以稳定依赖；中文文案与协议耦合 | `WorkOrderError` 携带 `code`/子类（PermissionError/StateError/ValidationError），API 按类型映射 403/400；文案与状态码解耦 |
| AI-6 | low | `backend/app/api/work_orders.py:256` | 列表 `total=len(items)`，是“当前页条数”，不是全量总数 | 前端若用 `total` 做分页/统计会错误；与 `limit` 语义混淆 | 另做 `select(func.count())` 返回全量 total，或字段改名 `returned` 并在 schema/文档注明 |
| AI-7 | medium（**待确认，可能误报**） | `backend/app/api/work_orders.py:188-222` | 创建工单未校验 `alert.status`，允许从 `closed/cancelled` 预警继续建单，并把预警状态回写为 `processing` | 已关闭预警被“重新打开”，统计口径混乱 | 若业务不允许，禁止从终态预警建单；若允许，需定义状态回写规则。**注：契约未明确禁止，且 PR 测试 `test_close_order_and_effectiveness` 显式覆盖“关闭后再建单”，可能是有意行为，故标为待确认** |
| AI-8 | medium（**可能误报**） | `backend/app/api/work_orders.py:415,438` | `close/cancel` 把 `alert.status` 写成 `closed`/`cancelled`，但 `RiskAlert.status` 是自由 `String(16)`，风险模块无枚举约束 | 若前端/统计按固定枚举处理，可能出现未预期值 | 在 risk 模块定义状态常量并复用；**注：当前模型确无枚举，此条可能不是缺陷而是设计缺失，标为可能误报** |
| AI-9 | low | `backend/app/api/work_orders.py:42,376` | 处置照片写入 `app/static/disposal/`，由 `main.py` 的 `/api/static` 静态挂载直接对外提供，URL 不含鉴权 | 任何知道 URL 的人可查看处置照片（含地块/作物上下文）；隐私与越权浏览风险 | 照片下载改为鉴权端点（校验角色/归属）或签名 URL；静态目录仅内网/短期缓存 |

## 2. AI 自评

- 高置信：AI-1、AI-2、AI-3（均能由 diff 直接判定，且有明确契约条款）。
- 中置信：AI-4、AI-5（实现事实清楚，严重度取决于团队对一致性的要求）。
- 低置信/可能误报：AI-7、AI-8（涉及未定义的业务规则/状态枚举）；AI-9 取决于部署边界（内网/公网）。
- 未覆盖：并发竞态（无行锁）、SQL/DB 约束、前端 UI 与后端契约对齐（前端文件不在 diff）、文档一致性（docs 不在 diff）。
