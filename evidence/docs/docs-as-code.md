# 文档即代码落地记录（任务三·表13 证据）

- 日期：2026-11-29
- 负责人：docs（脚本与 CI）；`.github/workflows/**` 的所有权属 build，本次按任务 t12 明确要求新增 `docs.yml`，未改动 build 的 `ci.yml`
- 工具：`scripts/check_docs.py`（Python 3.11 标准库；PyYAML 可选）、`.github/workflows/docs.yml`
- 结论：5 项实践中 **2 项已落地、3 项部分落地**；未落地原因与改进计划见下表，未用“已落地”掩盖。

## 1. 五项实践状态

| 实践项 | 落地状态 | 实现方式或工具 | 未落地时的原因与改进计划 |
|---|---|---|---|
| 文档与源码同仓库、同版本管理 | **已落地** | README、`docs/**`、`CHANGELOG.md` 均在本仓库；`VERSION=1.0.0` 与 CHANGELOG 版本一致；`docs/DESIGN_CONTRACT.md` 为唯一事实来源；不使用外部 wiki | — |
| 文档变更随功能提交同一 PR | **部分落地** | 文档与后端/前端改动在同一工作区、同一分支；`git status` 可见 `README.md`、`CHANGELOG.md`、`docs/**`、`scripts/check_docs.py`、`.github/workflows/docs.yml` 与功能代码同批变更；`docs.yml` 已配置 `pull_request` 触发 | 本工作区无 GitHub 远端，无法实际创建/合并 PR（任务红线也禁止 git 写操作），因此“同一 PR”只能以同仓库同变更集替代；接远端后由 PR 自动触发 `docs` workflow。改进：将“API/CHANGELOG 同步”加入 PR 模板与 reviewer checklist |
| API 文档由注解或代码生成 | **部分落地** | FastAPI 依据路由签名、pydantic schema、docstring 自动生成 OpenAPI（`/docs`、`/openapi.json`）；`docs/API.md` 为 AI 初稿 + 人工逐项对源码核验（20 处抽查，12 处修正），并在末尾附“源码对照表” | 未引入 Sphinx/pdoc/typedoc 生成站点（会新增构建依赖与配置）；`docs/API.md` 仍需人工维护。改进：后续可用 `openapi.json` 与文档字段做自动 diff，把“人工核对”降为“机器比对 + 人工确认” |
| 文档格式与链接的 CI 检查 | **已落地** | `scripts/check_docs.py`：UTF-8/NUL、代码块闭合与语言、`json` 可解析、必需章节、内部链接、workflow YAML 结构、占位符；`.github/workflows/docs.yml` 在 push/PR 调用 | — |
| 示例代码可执行或可验证 | **部分落地** | ① 文档内 `json` 代码块由 `check_docs.py` 用 `json.loads` 实际解析；② 风险评估示例由真实 `domain` 函数生成（`evidence/docs/api-sample-risk-assess.json`），核心数字（98 分/`sudden_rise`/6 部分）被 API 测试断言；③ curl 命令字段与 `schemas/**` 一致 | curl 未在文档 CI 中端到端执行：需要 PostgreSQL、模型权重、登录账号与 DeepSeek Key，CI 无这些前置条件；本轮也未启动服务实跑 curl。改进：在 CI 用 TestClient + 独立 schema 执行等价的 `tests/api`（已由 backend 的 pytest job 覆盖），并在文档中标注“curl 为等价验证” |

## 2. 检查项与判定规则

| 检查 | 规则 | 失败示例 |
|---|---|---|
| 编码 | 所有受检 `.md` 必须 UTF-8 可解码、无 NUL；BOM 仅告警 | 非 UTF-8 文件（如 GBK 保存） |
| 代码块 | 围栏成对；开启围栏必须有语言标注；语言在白名单；`json` 块必须 `json.loads` 成功 | 缺少语言标注、JSON 尾逗号 |
| 必需章节 | README（6 节）、CHANGELOG（1.0.0 + 4 类）、READERS、API、ARCHITECTURE、DEPLOYMENT、ADR-001/002、IMPORTANCE | 删除“快速开始”或 ADR 的“被否方案” |
| 内部链接 | Markdown 相对链接（含锚点/URL 编码）必须指向存在的文件/目录；忽略 http(s)/mailto/页内锚点 | `docs/API.md` 链接到不存在的文件 |
| YAML | `.github/workflows/*.yml` UTF-8、无 Tab 缩进；PyYAML 可用时真实解析；校验 `name/on/jobs` 与 job 的 `runs-on`/`uses`；`docs.yml` 必须调用 `check_docs.py` | workflow 语法错误、缺少 `runs-on` |
| 占位符 | 受检文档不得残留未完成的占位标记（脚本检测常见英文缩写） | 提交“待补充”占位 |

## 3. 本地实测输出

命令（工作区根目录）：

```powershell
cd D:\dsstudy\yolopest
$env:PYTHONIOENCODING='utf-8'
& D:\anaconda\envs\yolov12\python.exe scripts\check_docs.py --verbose
```

实测（2026-11-29，退出码 **0**）：

```text
  [OK] README.md (251 行)
  [OK] CHANGELOG.md (54 行)
  [OK] docs/ADR-001-知识库存储选型.md (96 行)
  [OK] docs/ADR-002-风险评分模型.md (112 行)
  [OK] docs/API.md (545 行)
  [OK] docs/ARCHITECTURE.md (348 行)
  [OK] docs/BUILD.md (118 行)
  [OK] docs/DEPLOYMENT.md (181 行)
  [OK] docs/ENVIRONMENT.md (125 行)
  [OK] docs/IMPORTANCE.md (6 行)
  [OK] docs/READERS.md (113 行)
  [OK] evidence/docs/ai-consistency.md (123 行)
  [OK] evidence/docs/api-draft-ai.md (46 行)
  [OK] evidence/docs/docs-as-code.md (88 行)
  [OK] evidence/docs/final-check.md (75 行)
  [OK] evidence/docs/readers-analysis.md (54 行)
文档检查通过：16 个 Markdown 文件、50 个内部链接、192 个标题、44 个代码块、2 个 workflow；IMPORTANCE 首段 197 个中文字符；错误 0 个、警告 0 个。
```

> 上表为全部文档就位后的最终复跑结果（含本文件），原始输出另存 `evidence/docs/logs/check-docs.log`（UTF-8，含退出码）。首次运行曾因 `README.md:24` 代码块漏语言标注失败 1 次，修复后通过；`docs-as-code.md` 曾因描述性文字包含占位符缩写被自身规则命中 1 次，改写后通过——两次都是脚本真实拦截，不是伪造“一次通过”。

## 4. CI 配置

`.github/workflows/docs.yml`：

- 触发：`push` / `pull_request`（仅 `**/*.md`、`scripts/check_docs.py`、workflow 自身变更时）+ `workflow_dispatch`；
- 环境：Ubuntu + Python 3.11；
- 步骤：`actions/checkout@v4` → `actions/setup-python@v5` → `python scripts/check_docs.py --verbose`；
- 与 `ci.yml`（backend pytest / frontend build+lint）并行，互不覆盖。

已验证：`docs.yml` 与既有 `ci.yml` 均可被 PyYAML 解析（`check_docs.py` 实测 2 个 workflow 通过，0 错误）；本工作区无 GitHub 远端，未实际触发 Runner（与 build 成员对 `ci.yml` 的记录口径一致）。

## 5. 价值与后续

- **能拦截的具体问题**：本任务中 `README.md` 曾有一个代码块漏写 `text` 语言标注，首次运行 `check_docs.py` 即报错（`README.md:24`），修复后通过；`docs/API.md` 的 `E2` 修正文案未落到文档时，二次关键词检索发现 `MISS` 并补入。
- **不能拦截的问题**：字段语义错误（如把 `files` 写成 `file`）、契约与实现差异（如关闭工单权限）——这些必须靠“AI 初稿 + 人工对源码核验”，见 `evidence/docs/ai-consistency.md`。
- **后续计划**：① 接入远端后把 `docs.yml` 设为 required check；② 用 `/openapi.json` 与 `docs/API.md` 做字段 diff；③ 把 README 的 curl 命令抽成可执行脚本，在本地冒烟环境运行（需 DB/模型/账号）。

## 6. 报告表13 逐项取值（t13 定稿，可直接引用）

| 实践项（模板原文） | 落地状态 | 实现方式或工具 | 未落地时的原因与改进计划 |
|---|---|---|---|
| 文档与源码同仓库、同版本管理 | **已落地** | README、`docs/**`、`CHANGELOG.md` 均在仓库；`VERSION=1.0.0` 与 CHANGELOG 一致；`docs/DESIGN_CONTRACT.md` 为唯一事实来源 | — |
| 文档变更随功能提交同一 PR | **部分落地** | t12 提交 `0526d29` 含 README/docs/CHANGELOG/脚本/workflow；t13 的定稿修订待与代码同批提交（docs 不执行 git 写操作）；`docs.yml` 已配 `pull_request` 触发 | 工作区无 GitHub 远端，无法创建实际 PR；接入远端后由 PR 触发 docs workflow，并在 PR 模板加入“API/CHANGELOG 同步”检查 |
| API 文档由注解或代码生成 | **部分落地** | FastAPI 自动生成 `/docs` 与 `/openapi.json`；`docs/API.md` 由 AI 初稿 + 人工逐项对源码核验（20 处抽查、13 处修正），附源码对照表 | 未引入 Sphinx/pdoc/typedoc（避免新增构建依赖）；改进：用 OpenAPI 与文档字段做自动 diff |
| 文档格式与链接的 CI 检查 | **已落地** | `scripts/check_docs.py` + `.github/workflows/docs.yml`；本次 exit 0（16 文件/50 链接/192 标题/44 代码块/2 workflow/0 错误，见 `evidence/docs/logs/check-docs.log`） | — |
| 示例代码可执行或可验证 | **部分落地** | `json` 代码块由脚本 `json.loads` 解析；风险示例由真实 domain 函数生成（`api-sample-risk-assess.json`），98 分/`sudden_rise` 被 API 测试断言；curl 字段与 schema 一致 | curl 未在 CI 端到端执行（需 DB/模型/账号）；改进：用 TestClient + 独立 schema 覆盖等价流程（现有 `tests/api` 40 passed） |
