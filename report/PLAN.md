# 第五章综合实验报告 — 填写计划（R0 产出）

> 任务：t6 [R0] 报告模板解析与数据需求清单
> 负责人：report（技术报告工程师）
> 生成时间：2026-11-29（Asia/Shanghai）
> 模板原件：`D:\study\高级软工\第五章 综合实验报告.docx`（只读，未修改）
> 仓库内副本：`report/template/第五章 综合实验报告.docx`（SHA256 与原件一致）
> 解析机读结果：`report/template.json`（由 `report/tools/generate_template.py` 从副本实际解析生成）
> 逐格清单：`report/fill-cells.md`（290 个待填单元格逐条列出：编号/方式/模板现有文字/填写提示）
> 一致性校验：`report/template-check.md`（21 项检查全部 PASS；命令 `report/tools/verify_template.py`）
> 原始解析转储：`report/_dump/raw_structure.json`、`report/_dump/raw_dump.txt`
> 报告根目录说明：契约 §2 规定 report 成员独占写入 `report/**`，仓库根为 `D:\dsstudy\yolopest`，因此本任务所有文件位于 `D:\dsstudy\yolopest\report\`（任务描述中的 `D:\dsstudy\report` 按仓库相对路径 `report/` 落地）。

## 0. 结论摘要（可核查）

| 项目 | 实测值 | 核查方式 |
|---|---|---|
| 段落数 | 163 | `report/template.json → counts.paragraphs` |
| 表格数 | 22（含封面信息表 1 张 + 编号表 21 张） | `counts.tables`；`docx` 中 `w:tbl` 计数 |
| 标题数 | 34（Heading 1×9、Heading 2×10、Heading 3×15） | `counts.headings`、`outline` |
| 待填单元格 | 290 | `counts.fill_cells` |
| 预留答题空行 | 28（§7 五题×4 行 = 20；§8 = 8） | `answer_slots`，每行 34 个全角空格 |
| 图片/内嵌对象 | 0 | `counts.inline_shapes` |
| 模板 SHA256 | `7455C80142894445BFBB77A3986D73C098893B799F4CAFFE03E6ABB7D9146516` | 原件与副本同哈希（`source.sha256`） |
| 页面 | A4 21.0×29.7cm，四边 2.5cm，页脚页码 | `page_setup` |
| 正文格式 | 宋体 + Times New Roman 12pt；表格 10.5pt、Table Grid | `page_setup` |

**模板异常（必须在 t16 保持原样，不得自行改号）**

1. **题注缺“表21”**：正文从“表20 过程证据清单”直接跳到“表22 AI 使用声明”。全文实际编号表为 表1–表20 + 表22，共 21 张；引用时按模板原编号写“表22”，并在正文说明模板缺号。
2. **五（三）2 的 300 字论证没有预留答题段**：P079 为要求段，P080 直接是小标题“3. 最佳实践：文档即代码”。t16 需在 P079 后插入 1 个 Normal 段落再写答案（保持宋体/Times New Roman 12pt）。
3. **行内空白**：封面“实验学期/实验日期”、表2“CPU　内存 GB”“Git 版本”、表18 关键数据列等，模板文字中夹空白，只能填空格、不得整格替换（否则丢失模板文字）。
4. **空单元格没有“(空)”字样**：模板中的待填格是真正的空段落（`cell.text == ""`），不是占位文本；填写时直接写入首个 run 即可，`fill-cells.md` 中显示为“（空白）”。

## 1. 封面信息（T1，8 行 × 2 列）

| 行 | 字段 | 模板现有值 | 待填 | 填写人 |
|---|---|---|---|---|
| R0 | 姓　　名 | 空 | 是 | 本人 |
| R1 | 学　　号 | 空 | 是 | 本人 |
| R2 | 专　　业 | 计算机应用技术（预填） | 否 | — |
| R3 | 班　　级 | 空 | 是 | 本人 |
| R4 | 指导教师 | 空 | 是 | 本人 |
| R5 | 实验学期 | “20   —20    学年第    学期”（行内空白） | 是 | 本人 |
| R6 | 实验日期 | “      年    月    日”（行内空白） | 是 | 本人 |
| R7 | 成　　绩 | 空 | 否（教师填写） | 教师 |

封面标题三段：P002“《高级软件工程》课程实验报告”（Title 样式）、P003“第五章  如何高效地进行软件开发”、P004“智能化开发全流程综合实验”。

## 2. 章节结构与段落定位

`report/template.json → outline` 给出全部 34 个标题及其段落号；加上封面标题共 3 段（P002–P004）。全部章节如下：

| 段落号 | 级别 | 标题 |
|---|---|---|
| P002 | Title | 《高级软件工程》课程实验报告 |
| P003 | Normal | 第五章  如何高效地进行软件开发 |
| P004 | Normal | 智能化开发全流程综合实验 |
| P011 | H1 | 一、实验基本信息（表1） |
| P014 | H1 | 二、实验目的（5 条，模板固定） |
| P020 | H1 | 三、实验环境与工具（表2） |
| P024 | H1 | 四、实验准备与总体要求 |
| P025 | H2 | （一）项目仓库要求（表3） |
| P029 | H2 | （二）总体实施要求 |
| P034 | H1 | 五、实验内容与要求 |
| P036 | H2 | （一）任务一　AI 辅助编程实践（表4–表7） |
| P039 | H3 | 1. 代码实现 |
| P043 | H3 | 2. 代码理解（对应 5.1.2） |
| P047 | H3 | 3. 代码调试 |
| P051 | H3 | 4. 代码可维护性 |
| P055 | H2 | （二）任务二　软件构建与依赖治理（表8–表11） |
| P057 | H3 | 1. 构建脚本与可复现性 |
| P061 | H3 | 2. 构建系统类型比较 |
| P064 | H3 | 3. 软件包管理与依赖治理 |
| P068 | H3 | 4. Dependabot 与智能构建 |
| P072 | H2 | （三）任务三　软件文档工程（表12–表14） |
| P074 | H3 | 1. 读者类型与文档类型 |
| P078 | H3 | 2. 文档重要性论证（≤300 字，无预留答题段） |
| P080 | H3 | 3. 最佳实践：文档即代码 |
| P083 | H3 | 4. AI 文档生成与一致性校验 |
| P087 | H2 | （四）任务四　代码审查（表15–表17） |
| P089 | H3 | 1. 审查准备与工作流程 |
| P092 | H3 | 2. 审查发现与问题分级 |
| P095 | H3 | 3. 自动化与智能化审查 |
| P100 | H1 | 六、实验记录与结果（表18–表20） |
| P101 | H2 | （一）任务完成情况汇总 |
| P103 | H2 | （二）小组分工 |
| P105 | H2 | （三）关键过程证据 |
| P108 | H1 | 七、问题分析与思考（5 题，每题 ≥150 字） |
| P140 | H1 | 八、实验总结（300–500 字） |
| P151 | H1 | 九、提交要求与学术规范 |
| P156 | H2 | （一）AI 使用声明（表22） |

## 3. 表1–表22 逐表映射（位置 → 数据来源 → 负责成员/任务）

> 每张表的全部待填单元格（含单元格 ID、填写方式、模板现有文字、填写提示）见 `report/fill-cells.md`；本节只给到表级映射。
> “待填”= `template.json` 中 `fill_required=true` 的单元格数；“状态”以 2026-11-29 的证据目录实况为准。
> 表格 ID `T1`–`T22` 是 docx 表格顺序，T1 为封面；`表N` 为模板题注编号。

| 表 | docx | 段落 | 维度 | 待填 | 数据来源（evidence 实际路径） | 负责成员/任务 | 当前状态 | 主要缺口 |
|---|---|---|---|---|---|---|---|---|
| 封面信息表 | T1 | P006 后 | 8×2 | 6 | 本人学籍信息 | report / t16，需人工提供 | 空白 | 姓名、学号、班级、指导教师、学期、日期 |
| 表1 实验基本信息 | T2 | P012 | 8×2 | 0 | 模板固定 | report / t6 原样保留 | 完整 | 无 |
| 表2 实验环境与工具 | T3 | P022 | 13×4 | 22 | `docs/ENVIRONMENT.md`、`evidence/env/env-probe.json`、`evidence/env/environment-probe.md`、`evidence/env/probe-run.log`、`evidence/build/baseline.md`、`evidence/build/logs/` | build / t1 + t4 | 部分可填（Python/pytest/FastAPI/PostgreSQL/Redis/Node/npm 已实测） | CPU 与内存需本机实测；CI 平台、静态分析、文档工具版本待 t4/t12 |
| 表3 仓库基线要求 | T4 | P027 | 6×3 | 0 | 模板固定要求 | report / t6 原样保留 | 完整 | 核验结论写入正文与表18 |
| 表4 AI 生成与人工修正 | T5 | P042 | 5×5 | 14 | `evidence/ai/prompts-*.md`、`evidence/ai/manual-fixes.md`、git diff | backend / t2 | **空**（`evidence/ai/` 仅 .gitkeep） | 3 轮提示词、采纳情况、修改行数与四类归因 |
| 表5 AI 解释核对 | T6 | P046 | 5×4 | 16 | `evidence/analysis/call-chain-firstpass.md`（已存在 4849B）、`evidence/analysis/ai-deviations.md`、`call-chain.mmd` | qa / t5 | 初稿已有，未定稿 | 需 t5 完成 ≥2 处偏差的源码行号与原因 |
| 表6 缺陷定位与修复 | T7 | P049 | 4×6 | 12 | `evidence/debug/D1-*.md`、`D2-*.md`、`D3-*.md`、`regression-before-after.log`、`backend/tests/test_defects.py` | backend（t7/t9）+ qa（t8） | **空** | D1–D3 尚未构造 |
| 表7 重构前后度量 | T8 | P053 | 6×4 | 15 | `evidence/analysis/complexity-before.json`（t7）、`complexity-after.json`（t9）、`evidence/test/coverage.json` | backend / t7 + t9 | **空** | 前后两组数字均需实测，禁止估值 |
| 表8 构建目标与耗时 | T9 | P059 | 6×5 | 18 | `evidence/build/build-targets.md`、`evidence/build/logs/*.log`、`evidence/build/repro-*.md`（t14） | build / t4 → 以 t14 为准 | 基线数据已有（`evidence/build/baseline.md`：pytest 2.24s、npm build 4.51s/失败、vite 兜底 9.84s） | 一键全流程与干净环境重建耗时、两次产物哈希/大小须等 **M3(t14)** |
| 表9 构建系统比较 | T10 | P063 | 7×4 | 18 | `evidence/build/build-system-comparison.md`（t4） | build / t4 | **空** | 对比系统未定（npm vs pnpm 或 Make vs CMake） |
| 表10 依赖清单与风险 | T11 | P066 | 5×6 | 20 | `evidence/deps/dependency-tree.txt`、`pip-audit.json`、`npm-audit.json`、`licenses.md` | build / t4 | **空**（`evidence/deps/` 仅 .gitkeep） | 漏洞编号/级别必须来自真实扫描 |
| 表11 依赖自动更新 | T12 | P070 | 6×3 | 10 | `.github/dependabot.yml`、`evidence/deps/dependabot-pr-*.md` + 截图 | build / t4 | **空** | 首次自动 PR 内容与合并/暂缓结论 |
| 表12 读者与文档需求 | T13 | P076 | 4×5 | 12 | `evidence/docs/readers-analysis.md`、README 修订前后对比 | docs / t12 | **空** | 三类读者缺口分析 |
| 表13 文档即代码 | T14 | P082 | 6×4 | 15 | `evidence/docs/docs-as-code.md`、`scripts/check_docs.py` 输出、CI workflow | docs / t12 + t13 | **空** | 未落地项须如实说明原因 |
| 表14 AI 文档一致性 | T15 | P085 | 6×5 | 20 | `evidence/docs/ai-doc-check.md`、`ai-doc-sample.md` | docs / t12 + t13 | **空** | 抽查 ≥10 处，合计比例需重算 |
| 表15 审查流程执行 | T16 | P091 | 7×3 | 6 | `evidence/review/pr-description.md`、`timeline.md`、PR 截图 | qa / t10 | **空**（`evidence/review/` 仅 .gitkeep） | 24 小时首轮意见时限等 6 环节实况 |
| 表16 审查意见 R1–R5 | T17 | P094 | 6×6 | 25 | `evidence/review/findings-R1-R5.md`（t10）、`recheck.md`（t11） | qa（t10）+ backend（t11） | **空** | ≥1 条阻断/严重；“已修复/暂缓”待 t11 复审 |
| 表17 三方审查对比 | T18 | P097 | 5×5 | 13 | `evidence/review/three-way-comparison.md`、`static-analysis.log`、`ai-review.md` | qa / t10 + t11 | **空** | 重合度须 t11 关闭意见后重算 |
| 表18 任务完成汇总 | T19 | P102 | 5×5 | 12 | `evidence/acceptance/report-data.json`（t15）、`git log`、`evidence/test/coverage.json`、`evidence/build/*` | report / t16，数据来自 t14 + t15 | **空** | 提交号与终值必须等 **M3(t14)+Q4(t15)** |
| 表19 小组分工 | T20 | P104 | 3×5 | 10 | 本人工学信息与分工 | report / t16，需人工提供 | 空白 | 2 名成员姓名/学号/占比 |
| 表20 过程证据清单 | T21 | P107 | 7×4 | 6 | `evidence/build/logs/`、`evidence/test/`、`evidence/deps/`、`evidence/analysis/`、`evidence/review/` | report / t16，路径由 t15 核定 | **空** | E1–E6 须 t15 验收时逐项确认存在 |
| 表22 AI 使用声明 | T22 | P158 | 6×5 | 20 | 各成员 AI 会话/提示词记录、`evidence/ai/`、`evidence/review/ai-review.md` | report / t16，汇总各成员记录 | **空** | 生成占比需按行数口径计算，不得凭印象 |

**按负责成员统计待填单元格**：build 88、qa 60、report 54（含封面 6 + 表19 10 + 表18 12 + 表20 6 + 表22 20）、docs 47、backend 41（多责任表按主责计：表6→backend、表13→docs）。

## 4. 文字题与字数要求

| 条目 | 位置 | 字数要求（模板原文） | 预留空行 | 数据依赖 |
|---|---|---|---|---|
| §7.1 | P110（题干）/P112–P115 | **≥150 字/题** | 4 行 | 表4（t2 人工修改分类与行数占比） |
| §7.2 | P116/P118–P121 | ≥150 字 | 4 行 | 表10/表11（t4 依赖与漏洞处置） |
| §7.3 | P122/P124–P127 | ≥150 字 | 4 行 | 表13（t12/t13 文档即代码），辅以表14 |
| §7.4 | P128/P130–P133 | ≥150 字 | 4 行 | 表17（t10/t11 重合度） |
| §7.5 | P134/P136–P139 | ≥150 字 | 4 行 | 表8 与 t14 两次构建校验值 |
| §8 实验总结 | P141/P143–P150 | **300–500 字** | 8 行 | 表18 终值（t15） |
| 五（三）2 文档重要性论证 | P079 之后 | **≤300 字** | **无（需插入段落）** | 表12（t12） |
| 表4 提示词要点 | T5.R1C1–R3C1 | **每轮 ≤50 字** | 单元格 | t2 |

- 字数口径：**中文字符数**（不含标点、空格、换行）。t16 写入后用脚本统计并在 `report/` 留校验输出。
- 28 个空行均为 34 个全角空格（`answer_slots`），不是普通空段；t16 应清空后写入答案，保留 Normal 样式，避免遗留空格导致排版空白。

## 5. 逐任务证据映射（report 取数清单）

| 任务 | 成员 | 报告消费点 | 必须提供的证据文件 |
|---|---|---|---|
| t2 B1 | backend | 表4、§7.1、表22 代码实现行 | `evidence/ai/prompts-*.md`、`manual-fixes.md`、提交 diff |
| t3 F1 | frontend | 表2 前端工具版本、表18 任务一产出、验收 | `evidence/frontend/*.md`、build/lint 日志 |
| t4 M2 | build | 表2、表8、表9、表10、表11、§7.2 | `evidence/build/*`、`evidence/deps/*` |
| t5 Q1 | qa | 表5（+ E5 调用图） | `evidence/analysis/call-chain*.md`、`ai-deviations.md`、`.mmd` |
| t7 B2 | backend | 表6 现象/复现、表7 重构前 | `evidence/analysis/complexity-before.json` |
| t8 Q2 | qa | 表6 AI 假设/验证 | `evidence/debug/D1-D3*.md` |
| t9 B3 | backend | 表6 根因修复、表7 重构后、表18 覆盖率/复杂度 | `evidence/test/coverage.json`、`complexity-after.json` |
| t10 Q3 | qa | 表15、表16、表17、§7.4、E6 | `evidence/review/*` |
| t11 B4 | backend | 表16 修改结果、表17 复核 | `evidence/review/recheck.md` |
| t12 D1 | docs | 表12、表13、表14、五（三）2、§7.3 | `evidence/docs/*` |
| t13 D2 | docs | 表13/表14 终稿、§7.3 | `evidence/docs/final-check.md` |
| t14 M3 | build | 表8 终值、表18 提交号、§7.5 | `evidence/build/repro-*.md`、`git log` |
| t15 Q4 | qa | 表18/表20/表22 汇总、§8 | `evidence/acceptance/report-data.json`、`checklist.md` |

## 6. 数据缺口清单

### 6.1 必须等 M3（t14）才能填

| 数据项 | 位置 | 原因 | 期望证据 |
|---|---|---|---|
| 一键全流程首次/增量耗时、产物路径 | 表8 第5行 | 需 `scripts/build.ps1` 定稿后在干净环境计时 | `evidence/build/build-targets.md`、`logs/build-all-*.log` |
| clean/compile/test/package 的“增量构建耗时” | 表8 R1–R4 | 需同一环境连续两次执行才有增量值 | 同上 |
| 两次构建产物校验值/文件大小 | §7.5、表8 说明 | 可复现性核心证据，必须 t14 实测 | `evidence/build/repro-*.md`、产物 SHA256 |
| 四任务的最终提交号 | 表18 第4列 | 提交号在 t14 收口后才固定；提前填写会失效 | `git log --oneline`、`report-data.json` |
| 部署/运行方式与 CI 结论 | 表2 CI 平台行、表13 CI 检查 | CI workflow 由 t4 落地、t14 定稿；最终检查结论以 t14 运行记录为准 | `.github/workflows/*`、运行记录 |

### 6.2 必须等 Q4（t15）才能填

| 数据项 | 位置 | 原因 | 期望证据 |
|---|---|---|---|
| 覆盖率终值、复杂度箭头（A→B） | 表18 R1C2 | 需 t9 后全量 pytest-cov，且 t11 修复后复跑 | `evidence/test/coverage.json` |
| 依赖数、漏洞数终值 | 表18 R2C2 | t4 扫描后 t14 依赖可能再变 | `evidence/deps/*.json` |
| 文档份数、AI 校验错误率 | 表18 R3C2 | 需 t13 文档定稿后统计 | `evidence/docs/final-check.md` |
| 审查意见条数、重合度 | 表18 R4C2、表17 末行 | 需 t11 关闭意见后重算 | `evidence/review/three-way-comparison.md` |
| E1–E6 存放位置 | 表20 第4列 | t15 验收时逐项确认文件存在与路径 | `evidence/acceptance/checklist.md` |
| AI 生成占比（5 个环节） | 表22 第4列 | 需按“AI 生成后人工改写行数/总行数”统一口径汇总 | 各成员记录 + `report-data.json` |
| §8 总结三点所需终值 | P143–P150 | 三点均引用终值数据 | 同上 |
| §7 全部引用数字 | P112–P139 | 各题要求引用终值，不得用中间值 | 同上 |

### 6.3 必须等其他任务（非 M3/Q4）

表4（t2）、表5（t5）、表6/表7（t7–t9）、表9/表10/表11（t4）、表12/表13/表14（t12/t13）、表15/表16/表17（t10/t11）；对应 evidence 目录当前仅有 `.gitkeep`（`evidence/ai`、`deps`、`debug`、`review`、`docs`、`test`、`acceptance`、`frontend`、`video`）。

### 6.4 需人工提供（无 evidence 可替代）

| 数据项 | 位置 | 说明 |
|---|---|---|
| 姓名、学号、班级、指导教师 | 封面 T1.R0/R1/R3/R4 | 学籍信息，只能本人提供 |
| 实验学期、实验日期 | 封面 T1.R5/R6 | 按实际学期填写；日期取提交日 |
| 小组成员姓名/学号/分工/工作量占比 | 表19 | 报告要求 2 人独立撰写，占比需两人确认 |
| 成绩 | 封面 T1.R7 | 教师填写，学生留空 |

### 6.5 模板自身缺口（非数据缺口，但 t16 必须处理）

1. 五（三）2 无答题段 → 插入段落（A2）。
2. 表21 缺号（A1）→ 保持原编号“表22”。
3. 表2 硬件行需实测 CPU/内存（可用 `Get-CimInstance Win32_Processor` / `Win32_ComputerSystem`，t16 采集并留日志）。

## 7. 填写规范（红线）

1. **只引用可核查数据**：每个数字必须能指向 `evidence/` 文件、git 提交或命令输出；找不到就不填，向队长报缺口。禁止估值、占位数字、示例数据。
2. **不修改模板骨架**：34 个标题、22 张表、题注文字、要求段落、页眉页脚不得改动；只填单元格、答题段，并按 A2 插入 1 段。
3. **不改编号**：缺号“表21”照原样保留；不得重排表格顺序。
4. **行内空白只补数字**：如“覆盖率      %”只填数字，保留“覆盖率”“%”。
5. **选项单元格择一**：如“完成／部分完成”，删除未选项，保留实际结论。
6. **格式**：表内 10.5pt（Times New Roman + 宋体）、居中列保持居中；正文 12pt；答案段 Normal 样式。
7. **字数**：§7 每题 ≥150 中文字符；§8 300–500；五（三）2 ≤300；表4 提示词 ≤50 字/轮。
8. **不写入敏感信息**：不出现真实 API Key、密码、token（沿用 M1 的安全处置）。
9. **两人报告独立**：§7、§8 不得与同组另一成员雷同（模板 P154 要求）。

## 8. t16 落笔前检查清单

- [ ] 表2：Python 3.11.17 / pytest 9.2.0 / FastAPI 0.115.11 / PostgreSQL 17.11 / Redis 5.0.7 / Node v22.22.1 / npm 10.9.4 与 `docs/ENVIRONMENT.md` 一致；Git、CPU/内存已实测
- [ ] 表4：3 轮提示词各 ≤50 字，终版含入库提交号与修改行数
- [ ] 表5：≥2 处偏差，附源码文件:行号与偏差原因
- [ ] 表6：D1/D2/D3 各含最小复现命令与 AI 首轮假设验证结论
- [ ] 表7：前后度量同口径，注明复杂度是否计入分支/异常
- [ ] 表8：引用 t14 的干净环境数据，含两次产物哈希/大小
- [ ] 表9：≥5 维度 + 明确选型结论
- [ ] 表10：漏洞编号与级别来自扫描原始输出，处置四选一
- [ ] 表11：五项配置 + 首次 PR 结果
- [ ] 表12/表13/表14：三类读者、五项实践状态、抽查 ≥10 处且合计比例可加总
- [ ] 表15/表16/表17：6 环节、R1–R5（≥1 阻断/严重）、重合度口径说明
- [ ] 表18/表20/表22：提交号与终值来自 t14/t15；E1–E6 路径存在；占比口径一致
- [ ] §7 五题各 ≥150 字，§8 300–500 字，五（三）2 ≤300 字（新增段落）
- [ ] 封面与表19 由本人提供并核对学号
- [ ] 全文检索确认无 “TODO”“XXX”“待填” 残留，且 28 个答题空行均已替换为正文
- [ ] 保存后重新用 python-docx 打开校验：22 张表、34 标题、无空答题段

## 9. 复现命令

```powershell
$py = "C:\Users\songyinghao\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"

# 1) 解析模板（生成 template.json）
& $py -X utf8 report\tools\generate_template.py

# 2) 生成逐格清单（生成 fill-cells.md）
& $py -X utf8 report\tools\render_fillcells.py

# 3) 一致性校验（生成 template-check.md，全部 PASS 时退出码 0）
& $py -X utf8 report\tools\verify_template.py

# 4) 校核模板副本与原件哈希一致
Get-FileHash "D:\study\高级软工\第五章 综合实验报告.docx","D:\dsstudy\yolopest\report\template\第五章 综合实验报告.docx" -Algorithm SHA256
```

解析脚本只读模板副本，输出 `report/template.json`、`report/fill-cells.md`、`report/template-check.md`；模板原件与副本均未被写入（SHA256 相同可证）。
