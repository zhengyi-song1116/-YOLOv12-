# AI 生成文档一致性抽查（任务三·表14 证据）

- 日期：2026-11-29（Asia/Shanghai）
- 文档生成：AI 助手（DeepSeek Harness `docs` 成员会话）依据 `docs/DESIGN_CONTRACT.md` §4–§5 与任务描述起草 API 文档初稿；**生成时未阅读后端源码**。初稿原文保留在 [`api-draft-ai.md`](api-draft-ai.md)（含 `P/R/S/B` 编号）。
- 人工核验：docs 成员逐项阅读 `backend/app/api/{knowledge,risk,work_orders}.py`、`backend/app/schemas/{knowledge,risk,work_order}.py`、`backend/app/domain/{knowledge,risk,advice,work_order}.py`、`backend/app/core/roles.py`、`backend/tests/api/**`，并与 `evidence/test/api-tests.md`（B1 基线 34 passed；B4 后 40 passed）交叉核对。
- 最终文档：[`docs/API.md`](../../docs/API.md)（所有错误项已修正；修正后二次检索 13/13 命中）。
- 抽查规模：**20 处**（参数 5、返回值/异常 8、示例 3、业务语义 4），覆盖 15 个新增端点中的 13 个。

## 1. 汇总（4 类错误 + 合计）

| 错误类型 | 抽查项数 | 错误项数 | 错误比例 | 典型错误举例 |
|---|---:|---:|---:|---|
| 参数遗漏或类型错误 | 5 | 3 | **60.00%** | `P4`：照片上传字段名写成单数 `file`，实际是 `files`（多文件 `list[UploadFile]`） |
| 返回值或异常描述不实 | 8 | 5 | **62.50%** | `R1`：`POST /risk/assess` 响应漏写 `assessment`；`E1`：预警详情漏写越权 403 |
| 示例不可运行或结果不符 | 3 | 2 | **66.67%** | `S1`：示例写 `high/76`，真实输入结果为 `severe/98`；`S2`：关闭效果写成 `effective`（非法枚举） |
| 业务语义解释偏差 | 4 | 3 | **75.00%** | `B1`：分支优先级把 `low_confidence` 排在 `kb_missing` 前；`B3`：关闭工单误写“仅被指派人”；`B4`：误以为关闭单条工单即把预警置 `closed` |
| **合计（最终）** | **20** | **13** | **65.00%** | — |

> 比例口径：`错误项数 / 抽查项数`，各类独立计算；合计按 13/20 直接相加计算（不是四类比例的简单平均）。13 条错误均为**可定位到源码行**的事实性错误，不包含措辞/排版类主观问题。
>
> 时点说明：初查在 2026-11-29 17:20–17:32 完成（当时 12/20=60%）；backend 在 B4（t11）修改了工单关闭权限、照片上传与预警状态推导并冻结（见附录 A）。t13 按最终代码重新核对：B4 的“关闭单条即置 closed”在最终实现下不成立，故最终统计为 **13/20 = 65%**；最终 `docs/API.md` 已按 B4 后实现修正，13 条修正项复核 13/13 命中。

### 1.1 最终统计（t13 定稿）

| 指标 | 值 |
|---|---:|
| 抽查项数 | 20 |
| 错误项数 | 13 |
| 总错误率 | **65.00%** |
| 分类错误率 | 参数 60.00%；返回值/异常 62.50%；示例 66.67%；业务语义 75.00% |
| 最危险类别 | 业务语义（3/4）——必须读源码与测试才能发现 |
| 初查 vs 终稿 | 初查 12/20=60%；B4 冻结后复核 13/20=65%（新增 B4 状态语义）；最终文档 13/13 修正 |
| 典型错误 | `file` vs `files`；`high/76` vs `severe/98`；漏 `assessment`；漏越权 403；分支优先级颠倒；关闭权限/证据前置；预警状态推导 |

## 2. 逐项核对表

| ID | 类别 | AI 初稿表述 | 源码事实 | 源码位置 | 判定 | 最终文档处理 |
|---|---|---|---|---|---|---|
| P1 | 参数 | `POST /risk/assess` 请求含 8 个字段：`detection_id/plot_id/crop/growth_stage/items/history/temperature/humidity` | 字段集合一致（`items` 元素含 `pest_name/count/confidence`，`history` 元素含 `date/count`） | `schemas/risk.py:10-36` | ✅ 正确 | `/risk/assess` 请求表沿用 |
| P2 | 参数 | `PATCH /work-orders/{id}/assign` 请求体只有 `{assignee_id}` | 实际还接受 `assignee_name`（服务端忽略）与 `assignee_role`（必须与目标真实角色一致，否则 400）；目标用户必须真实为 operator/expert | `schemas/work_order.py:20-31`；`work_orders.py:350-377` | ❌ 错误（遗漏） | 补全三个字段、忽略姓名与角色一致性校验（API §4 assign） |
| P3 | 参数 | `GET /work-orders` 参数只有 `status/plot_id/mine` | 还有 `limit`，默认 50、范围 1–200 | `work_orders.py:228-236` | ❌ 错误（遗漏） | 补 `limit` 与越界 422（API §4 列表） |
| P4 | 参数 | 照片上传字段名 `file`（单文件） | 字段名 `files`，类型 `list[UploadFile]`，可多文件；B4 后新增单次 ≤5 张与文件头校验 | `work_orders.py:415-452` | ❌ 错误（名称/类型） | 改为 `files` 多文件、单次 ≤5 并给多 `-F` 示例（API §4 photos） |
| P5 | 参数 | `GET /knowledge/pests` 参数 `crop`、`q` | `crop` 精确匹配 `crops`；`q` 为多字段子串搜索 | `knowledge.py:47-60`；`domain/knowledge.py:199-220` | ✅ 正确 | 沿用并补充匹配范围（API §2） |
| R1 | 返回值 | assess 响应只有 `{alert_id, advice, role_view}` | 还有 `assessment`（整体评估明细，含每害虫因子与 `items[]`） | `schemas/risk.py:38-44`；`risk.py:253-258` | ❌ 错误（遗漏） | 补 `assessment` 字段说明（API §3） |
| R2 | 返回值 | 知识库列表条目含 `risk_thresholds` | 列表用 `thresholds`；`risk_thresholds` 只在详情出现 | `knowledge.py:17-44`；`schemas/knowledge.py:9-32` | ❌ 错误（字段名/位置） | 列表写 `thresholds`，详情写两者（API §2） |
| R3 | 返回值 | 工单统计返回 `total/closed/completion_rate/average_close_hours/effectiveness_distribution` | 还有 `active_total/cancelled/overdue_count/status_distribution/repeated_alerts` | `schemas/work_order.py:94-102`；`domain/work_order.py:373-431` | ❌ 错误（遗漏） | 补全 10 个字段表（API §4 stats） |
| R4 | 返回值 | 工单详情含 `alert_summary`（关联预警摘要） | `_payload` 注入 `alert_summary`，含 `id/plot_id/crop/growth_stage/pest_name/risk_level/risk_score/status/created_at` | `work_orders.py:132-151,269-279` | ✅ 正确 | 沿用并列出子字段（API §5.2） |
| R5 | 返回值 | 区域汇总返回 `days/total_alerts/level_distribution/plot_ranking/work_order_stats/repeated_alerts/resource_suggestions` | 字段一致；`work_order_stats` 为 `compute_stats` 完整输出 | `schemas/risk.py:84-93`；`risk.py:353-363` | ✅ 正确 | 沿用并注明 `work_order_stats` 结构（API §3） |
| E1 | 异常 | `GET /risk/alerts/{id}` 只写“不存在 404” | 还存在越权 403：`user` 访问他人预警 → 403 | `risk.py:287-300` | ❌ 错误（遗漏异常） | 补 403 与触发条件（API §3） |
| E2 | 异常 | `assess` 的 `confidence` 超出 0–1 会“自动截断”后继续 | API 层先校验：`<0 或 >1` → 400 `识别置信度必须在 0 到 1 之间`；domain 的 `clamp` 仅在合法输入后使用 | `risk.py:127-132`；`schemas/risk.py:17-22`；`domain/risk.py:400-403` | ❌ 错误（行为不符） | 改为 400 并给出中文 detail（API §3、§9 D1） |
| E3 | 异常 | `POST /work-orders/{id}/cancel` 非管理员 403 | `require_admin` → 403；另：原因为空/状态不符 → 400 | `work_orders.py:522-542`；`core/roles.py:51-52`；`domain/work_order.py:289-300` | ✅ 正确 | 沿用并补 400 场景（API §4 cancel） |
| S1 | 示例 | 46 头/0.92/12→18→31 → `high`、76 分 | 实测 `severe`、**98** 分；`branch=sudden_rise`；原因含 2.1 倍、+158%、连续上升 | `domain/risk.py:429-447`；`tests/api/test_risk_api.py:21-42`；`evidence/docs/api-sample-risk-assess.json` | ❌ 错误（结果不符） | 用真实输出替换，并给完整样例文件（API §3） |
| S2 | 示例 | 关闭示例 `{"effectiveness":"effective"}` | 合法值只有 `improved/unchanged/worse`；其他值 → 400 | `domain/work_order.py:28-31,260-287` | ❌ 错误（示例不可运行） | 改为 `improved` 并列出枚举（API §4 close） |
| S3 | 示例 | 详情 `monitoring` 与 `measures.monitoring` 内容一致 | `KnowledgeEntry.monitoring` 属性返回 `measures["monitoring"]` 的副本，二者同源 | `domain/knowledge.py:101-106`；`knowledge.py:31-44`；`backend/data/pest_knowledge.json` | ✅ 正确 | 沿用并给真实 JSON 片段（API §2） |
| B1 | 业务语义 | 多分支优先级：`low_confidence > kb_missing > multi_pest > sudden_rise > standard` | 实际 `kb_missing` 最高：`kb_missing > low_confidence > multi_pest > sudden_rise > standard` | `domain/advice.py:119-129`；`tests/domain/test_advice.py:146-161` | ❌ 错误（优先级颠倒） | 修正顺序并给触发表（API §3.1） |
| B2 | 业务语义 | `low_confidence` 与 `kb_missing` 分支禁止用药建议 | 立即/短期措施走专用文案（送检、物理监测、隔离），测试用禁用词表断言 | `domain/advice.py:244-282`；`tests/domain/test_advice.py:43,97-116` | ✅ 正确 | 沿用并说明“送检/复核”分支行为（API §3.1） |
| B3 | 业务语义 | 关闭工单“仅被指派人” | 当前实现为“被指派人或 admin”，且要求已有复核记录与至少 1 张处置后照片；operator/expert 非被指派人 → 403 | `work_orders.py:489-519`；`domain/work_order.py:260-287`；`tests/api/test_work_orders_api.py:317-347` | ❌ 错误（权限与前置条件均不完整） | 按当前实现补“被指派或 admin + 复核 + 照片”（API §4 close） |
| B4 | 业务语义 | 创建工单后预警 `processing`；关闭后 `closed`；取消后 `cancelled` | 创建后 `processing` 正确；但关闭/取消后预警状态由该预警下全部工单推导（`derive_alert_status`），仅当全部工单终态才变 `closed/cancelled` | `work_orders.py:209-217,511-513,534-536`；`domain/work_order.py:84-101`；`tests/api/test_work_orders_api.py:263-314` | ❌ 错误（最终代码下） | 已改为“按工单集合推导”并写清规则（API §5.1、§4 close/cancel）；见附录 A |

## 3. 错误分布与原因分析

| 观察 | 数据 | 原因 |
|---|---|---|
| 返回值/异常类错误最多 | 5/8 = 62.5% | 契约 §5 只给“返回 `{alert_id, advice, role_view}`”等概括性描述，未列完整 schema；AI 按契约字面生成，漏掉实现新增字段与越权分支 |
| 参数类错误集中在“可选项/字段名” | 3/5 = 60% | 契约只写主参数（如 assign 只写 `assignee_id`），实现为兼容前端增加了可选字段；照片字段名属典型 FastAPI 惯例误判（`file` vs `files`） |
| 示例类错误均为“结果/枚举不符” | 2/3 = 66.7% | 初稿未运行代码，按“高风险”直觉写 76 分；未核对 `effectiveness` 枚举 |
| 业务语义类错误最危险 | 3/4 = 75% | 分支优先级、关闭权限、预警状态推导均属“契约未写全/实现演进”，仅读契约无法发现；必须读代码 + 测试 |
| 合计（最终） | 13/20 = 65% | 说明**仅凭契约生成 API 文档不可靠**，必须“AI 起草 + 人工对源码逐项核验 + 测试交叉验证” |

## 4. 修正后二次核验

对 13 条修正项在最终 `docs/API.md` 中做关键词/语义检索，结果 **13/13 命中**（2026-11-29）：

```powershell
cd D:\dsstudy\yolopest
& D:\anaconda\envs\yolov12\python.exe -X utf8 -c "
from pathlib import Path
t=Path('docs/API.md').read_text(encoding='utf-8')
checks={'P2':'assignee_role','P3':'limit','P4':'files','R1':'assessment','R2':'thresholds',
 'R3':'overdue_count','E1':'403','E2':'识别置信度必须','S1':'severe','S2':'improved',
 'B1':'kb_missing > low_confidence','B3':'被指派人或 admin','B4':'按工单集合推导'}
for k,v in checks.items(): print(('OK' if v in t else 'MISS'),k,v)
"
```

实测输出：`OK` 13 条、`MISS` 0 条（`E2` 首次检索因文案为“置信度不在 0–1”未命中，已把源码中文 detail 原文补入文档后复测通过；`B3` 在 B4 冻结后按“被指派人或 admin + 复核 + 照片”更新文案；`B4` 按“预警状态按工单集合推导”更新文案，均命中）。

## 5. 人工核验范围与未覆盖项

**已核验**

- 15 个新增端点中 13 个（P/R/E/S/B 覆盖参数/返回值/异常/示例/语义；知识库 2 个、风险 4 个、工单 7 个）。
- 所有 400/403/404 主要分支均有源码行或 API 测试断言支撑；B4 后复跑 `pytest tests/api`（cwd=`backend`）实测 **40 passed, 2 warnings in 49.09s，退出码 0**（`evidence/docs/logs/pytest-api.log`；B1 基线为 34 passed，见 `evidence/test/api-tests.md`）。
- 真实数据样例由 `domain` 函数生成（`evidence/docs/api-sample-risk-assess.json`），非手写。

**未覆盖（如实声明）**

1. 既有检测/视频/认证端点的文档一致性（不在本任务“新增端点”范围）；
2. 运行时性能、并发与限流行为（无压测证据）；
3. OpenAPI 自动生成 schema 与本文档的逐字段自动 diff（当前为人工核对 + 关键词复核）；
4. 前端服务层归一化逻辑的字段兼容性（`riskService/workOrderService` 支持多命名，文档只写后端标准名）。

## 6. 结论

- AI 初稿在 20 处抽查中最终错误 13 处（65%；初查 12 处/60%，B4 冻结后复核新增 1 处语义变化），**参数/返回值/异常/示例四类均有错误**，证明“AI 生成文档必须逐项对源码核验”不是形式要求。
- 错误全部在最终文档中修正；其中 `E2`、`B1`、`B3`、`B4` 涉及契约与实现差异/语义演进，已在 `docs/API.md` §3/§4/§5.1/§9 明确为最终契约，避免后续读者再次误用。
- 建议后续把“API 变更必须同步 docs/API.md + CHANGELOG”纳入 PR 检查（见 `evidence/docs/docs-as-code.md`），并用 `scripts/check_docs.py` 在 CI 拦截链接/章节/编码问题。

## 附录 A：核对后代码变更（B4/t11，2026-11-29 17:34）

抽查完成后，backend 在 t11 对工单模块做了以下修改（`git diff backend/app/api/work_orders.py backend/app/domain/work_order.py` 可核查），最终文档已同步：

| 变更 | 旧行为（抽查时） | 新行为（最终文档采用） | 文档落点 |
|---|---|---|---|
| 关闭权限 | 任意 admin/operator/expert 可关闭，未校验被指派人 | 仅被指派人或 admin；且需复核记录 + 处置后照片 | API §4 close；ARCH §4/§5.2 |
| 预警状态 | 关闭→`closed`、取消→`cancelled`，单条工单直接覆盖 | `derive_alert_status` 按该预警全部工单推导 | API §5.1、§4 close/cancel |
| 指派校验 | `assignee_name`/`assignee_role` 可覆盖，目标不存在 404 | 姓名忽略；角色必须与真实角色一致；目标不存在 **400** | API §4 assign |
| 照片上传 | 仅后缀/Content-Type/≤5MB | 增加单次 ≤5 张、文件头校验、失败回滚清理 | API §4 photos |
| 建单前置 | 不校验预警终态 | `closed/cancelled` 预警拒绝建单（400） | API §4 create |

> 这些变更说明“AI 初稿 + 一次人工核对”仍不足以保证长期一致：代码在并发演进，必须由 t13（文档定稿与一致性复核）在代码冻结后重跑抽查，并把 `check_docs.py` 作为最低门槛。
>
> 冻结确认：2026-11-29 17:46 backend 回复 t11/B4 **代码已冻结**，最终公开行为与本附录 5 项一致（close 权限/证据、assign 400/姓名忽略/角色校验、photos ≤5+magic+原子、create 终态拒绝、alert 状态按工单集合推导、异常类型映射 403/400）。本文件与 `docs/API.md` 已按该清单收口。
