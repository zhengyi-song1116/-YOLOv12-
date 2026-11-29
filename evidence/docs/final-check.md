# 文档定稿与一致性复核（t13 / D2）

- 时间：2026-11-29 17:53–18:06（Asia/Shanghai）
- 仓库：`D:\dsstudy\yolopest`
- 输入基线：backend B4 提交 `36a167c`（fix(work-orders): 修复评审 R1-R5）、docs t12 提交 `0526d29`、QA 缺陷提交 `9e25bfc`；t13 文档修改仍在工作区（docs 成员不执行 git 写操作，由队长统一提交）。
- 范围：只改 `README.md`、`CHANGELOG.md`、`docs/**`、`evidence/docs/**`；**未修改任何业务源码**。工作区中 `backend/app/services/video*.py` 的变更来自 t9（B3），不属 t13。

## 1. 命令与结果

| # | 命令（工作目录） | 退出码 | 关键输出 | 证据 |
|---|---|---:|---|---|
| 1 | `python scripts/check_docs.py --verbose`（仓库根） | **0** | 16 个 Markdown、50 个内部链接、192 个标题、44 个代码块、2 个 workflow、**0 错误/0 警告**；IMPORTANCE 首段 197 中文字符 | `evidence/docs/logs/check-docs.log` |
| 2 | `python -m pytest tests/api`（backend） | **0** | **40 passed, 2 warnings in 49.09s** | `evidence/docs/logs/pytest-api.log` |
| 3 | `python -m pytest tests`（backend） | **0** | **120 passed, 1 skipped, 16 warnings in 56.41s** | `evidence/docs/logs/pytest-full.log` |
| 4 | 13 项修正关键词复核（Python 单行脚本，见 `ai-consistency.md` §4） | **0** | `OK` 13 / `MISS` 0 | `evidence/docs/ai-consistency.md` |
| 5 | `git log --oneline -3` | 0 | `36a167c` → `0526d29` → `9e25bfc` | git 输出（本文档记录） |

> 说明：`pytest tests/api` 与全量 `pytest tests` 均在 B4 代码冻结后复跑；全量 120 passed/1 skipped 表示 QA 的 D1–D3 缺陷用例在 t9 修复后已通过（工作区 video 修复尚未提交，提交号未固定）。

## 2. 本轮发现与处理

| # | 问题 | 位置 | 处理 | 状态 |
|---|---|---|---|---|
| P1 | “已知差异”仍残留“原 D1 关闭未校验”“D8/D9”历史描述，与 B4 后最终契约冲突 | `docs/API.md` §9 | 删除历史说明与 D8/D9；§9 改为“契约未覆盖/需明确的最终实现约束（D1–D7）”；关闭/assign/photos/预警状态在 §4/§5.1 写为最终契约 | ✅ 已修复 |
| P2 | 工单请求/响应/错误码需按 B4 冻结清单逐项校对 | `docs/API.md` §4、§5.1、§6 | 校对：close=被指派或 admin+复核+照片；assign 目标不存在 400/姓名忽略/角色一致性；photos≤5+magic+原子；终态预警拒建单；alert 状态按工单集合推导；异常类型映射 403/400 | ✅ 已修复 |
| P3 | B4 提交改动 `schemas/work_order.py`、`domain/work_order.py` 行号，报告引用的文件:行号漂移 | `docs/API.md` §9/§10、`docs/ARCHITECTURE.md`、`evidence/docs/ai-consistency.md` | 全部更新为当前行号（如 assign schema 20–31、close domain 260–287、photos API 415–486、close API 489–519、cancel API 522–542） | ✅ 已修复 |
| P4 | README/CHANGELOG 的测试数字与 B3 修复状态过期 | `README.md`、`CHANGELOG.md`、`docs/DEPLOYMENT.md` | 更新为 t13 全量 120 passed/1 skipped；CHANGELOG 增加“根据 Q3 评审 R1–R5 修复”与“视频 D1–D3 修复”条目 | ✅ 已修复 |
| P5 | AI 一致性统计需按最终代码重算（B4 后 B4 语义由正确变错误） | `evidence/docs/ai-consistency.md` | 初查 12/20=60%，最终复核 **13/20=65%**；分项 参数 60%、返回值/异常 62.5%、示例 66.7%、业务语义 75%；13 条修正复核 13/13 | ✅ 已修复 |
| P6 | docs-as-code 实测输出与当前文件行数不一致 | `evidence/docs/docs-as-code.md` | 同步为 16 文件/50 链接/192 标题/44 代码块/2 workflow；补“报告表13 逐项取值” | ✅ 已修复 |
| P7 | 表12 需补全读者分析数据 | `evidence/docs/readers-analysis.md` | 三行模板值 + 农技专家第 4 行完整数据；README 修订前后 blob/字节数更新 | ✅ 已修复 |
| P8 | `docs.yml` 未在 GitHub Runner 实际运行；Docker 路线未验证 | CI/部署 | 如实保留：docs 仅本地等价验证；DEPLOYMENT 标注 gunicorn/Node 版本风险 | ⚠️ 已知限制 |

## 3. 最终契约核对（B4 冻结清单 ↔ 文档）

| 行为 | 代码事实（文件:行） | 文档位置 | 一致 |
|---|---|---|---|
| close 权限与证据 | `work_orders.py:489-519`；`domain/work_order.py:260-287`（被指派或 admin、in_progress、复核、照片、效果枚举） | API §4 close、§9 说明 | ✅ |
| close 错误码 | 越权 403；状态/缺复核/缺照片/效果非法 400 | API §4 close、§6 | ✅ |
| assign 校验 | `work_orders.py:350-384`；目标不存在 400；目标真实 role 必须 operator/expert；`assignee_role` 不一致 400；`assignee_name` 忽略 | API §4 assign | ✅ |
| photos | `work_orders.py:415-486`；≤5 张/≤5MB/jpg-png-webp/magic/先校验后落盘/失败清理/非指派人 403 | API §4 photos、§9 说明 | ✅ |
| create 终态拒绝 | `work_orders.py:254-258`；closed/cancelled → 400 | API §4 create | ✅ |
| alert 状态推导 | `domain/work_order.py:84-101`；`work_orders.py:209-217,511-513,534-536`；行锁 | API §5.1、§4 close/cancel、ARCH §4/§5.2 | ✅ |
| 错误映射 | `domain/work_order.py:56-101`；Permission→403，State/Validation→400 | API §6 | ✅ |

## 4. 报告表12/表13 数据落点

- **表12（读者类型与文档需求）**：`docs/READERS.md`（4 类读者、问题/文档/深度/缺口）；可直接引用文本见 `evidence/docs/readers-analysis.md` §3（模板 3 行 + 农技专家第 4 行）。
- **表13（文档即代码落地）**：`evidence/docs/docs-as-code.md` §6 给出 5 个实践项的“已落地/部分落地 + 工具 + 原因/改进”逐项取值；本地检查输出见同文件 §3、`evidence/docs/logs/check-docs.log`。
- **表14（AI 文档一致性）**：`evidence/docs/ai-consistency.md` §1.1 最终统计（20 项/13 错/65%，四类比例），逐项明细见 §2，初稿见 `evidence/docs/api-draft-ai.md`。

## 5. 报告将引用的路径与行号（t13 核对时点）

| 文档 | 引用位置 | 行号 |
|---|---|---:|
| `README.md` | 项目简介 / 三大创新点 / 环境要求 / 快速开始 / 配置说明 / 常见问题 | 7 / 18 / 43 / 63 / 140 / 206 |
| `docs/API.md` | 风险接口 / assess / 工单接口 / close / 错误码 / 最终约束 / 源码对照 | 140 / 142 / 293 / 418 / 466 / 511 / 525 |
| `docs/ARCHITECTURE.md` | 分层架构 / 闭环流程 / 关键时序 / 数据模型 | 17 / 139 / 179 / 261 |
| `docs/READERS.md` | 读者类型总览 / 文档地图 | 8 / 91 |
| `docs/DEPLOYMENT.md` | 本地部署 / 环境变量 / 已知限制 | 30 / 91 / 140 |
| `CHANGELOG.md` | 1.0.0 / Fixed | 5 / 33 |
| `docs/ADR-001-知识库存储选型.md` | 决策 / 被否方案 | 19 / 29 |
| `docs/ADR-002-风险评分模型.md` | 决策 / 被否方案 | 18 / 72 |
| `docs/IMPORTANCE.md` | 论证首段（197 个中文字符） | 3 |
| `evidence/docs/ai-consistency.md` | 最终统计 / 逐项核对 | 23 / 35 |
| `evidence/docs/docs-as-code.md` | 五项状态 / 表13 取值 | 8 / 80 |
| `evidence/docs/readers-analysis.md` | 表12 数据 / 修订动作 | 31 / 42 |

> 行号以本文件生成时的文档为准；若 t13 后继续改文档，需同步更新本表。

## 6. 遗留与后续

1. `.github/workflows/docs.yml` 已就绪但工作区无 GitHub 远端，未触发 Runner；本地等价检查 exit 0。
2. Docker 路线未在目标环境验证（`gunicorn` 未声明、前端镜像 Node 18 vs 实测 Node 22），已在 DEPLOYMENT §6/§7 标注。
3. 全量 `pytest tests` 当前 120 passed/1 skipped，其中 video D1–D3 修复来自 t9 工作区（提交号待 M3 固定）；若 t9 再改 video，不影响本文档新增接口契约。
4. 报告引用行号可能随后续文档编辑漂移；最终提交前以本文件 §5 复核一次。
