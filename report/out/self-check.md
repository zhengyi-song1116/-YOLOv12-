# 报告自检（t16）

- 时间：2026-11-29T18:55:58+08:00
- 文档：`D:\dsstudy\yolopest\report\out\第五章 综合实验报告（完成版）.docx`
- 命令：`python -X utf8 report/tools/self_check.py`
- 结论：**PASS**（32/32 项通过）

## 1. 概况

| 项 | 值 |
|---|---|
| 段落数 | 160 |
| 表格数 | 23（模板 22 + 附录 B 数据对照 1） |
| 标题数 | 36 |
| 内嵌图片 | 5（均 16.0 cm 宽、居中） |
| 写入的待填单元格 | 282 个（另封面姓名 1 个单独写入） |
| 按任务留空 | 8 个（封面 6 + 表19 学号 2） |
| §7 五题中文字数 | 201、165、198、173、179 |
| §8 中文字数 | 315 |
| 五（三）2 中文字数 | 97 |

## 2. 交付物校验

| 文件 | 字节 | SHA256 |
|---|---|---|
| DOCX | 485810 | f365bfefec48f5dfd7e8e4b06b34b3e1f6212b5d48724791914e98d3891996c7 |
| PDF | 1056557 | 6247be4e982334e7b974e1d3f88f997b435b1957dcc0fa8e98bba931d527ee65 |

## 3. 截图清单（截屏时已裁剪侧栏，报告未再编辑）

| 文件 | 尺寸 | 字节 | SHA256 前 16 |
|---|---|---|---|
| ai-chat-01-team-overview.png | 1009×829 | 92233 B | 68687b49120f3362… |
| ai-chat-02-deepseek-api.png | 1009×829 | 83014 B | 7519f7dd24b8940c… |
| ai-chat-03-b1-report.png | 1009×829 | 82079 B | 5f8b91dd9fc3dfa8… |
| ai-chat-04-defects-and-q3.png | 1009×829 | 90803 B | 866833b9ec490101… |
| ai-chat-05-security-alert.png | 1009×829 | 93223 B | 6c910ca0c6f25fd3… |

> 截图来源、时间、会话 ID、裁剪与脱敏说明见 `evidence/screenshots/README.md`；报告中五条图注均标注来源与文件名。

## 4. 逐项检查

| 检查项 | 结果 | 细节 |
|---|---|---|
| docx 可重新打开 | PASS |  |
| 表格数 = 23（模板 22 + 附录数据对照 1） | PASS | 实测 23 |
| 内嵌图片 = 5 | PASS | 实测 5 |
| 图 1 宽 16.0 cm、居中 | PASS | 16.00 cm |
| 图 2 宽 16.0 cm、居中 | PASS | 16.00 cm |
| 图 3 宽 16.0 cm、居中 | PASS | 16.00 cm |
| 图 4 宽 16.0 cm、居中 | PASS | 16.00 cm |
| 图 5 宽 16.0 cm、居中 | PASS | 16.00 cm |
| 290 个待填单元格均已处理（无意外空白） | PASS |  |
| 按任务留空 8 格（封面 6 + 表19 学号 2） | PASS | 8 |
| 封面姓名已填 | PASS | 宋英豪 |
| 表20 新增 E7（AI 对话截图） | PASS | ['E7', 'AI 对话记录截图', '任务一~四与安全处置', 'evidence/screenshots/ai-chat-01~05.png、README.md'] |
| §7 答案 5 段 | PASS | 5 |
| §7.1 ≥150 中文字符 | PASS | 201 |
| §7.2 ≥150 中文字符 | PASS | 165 |
| §7.3 ≥150 中文字符 | PASS | 198 |
| §7.4 ≥150 中文字符 | PASS | 173 |
| §7.5 ≥150 中文字符 | PASS | 179 |
| §8 300–500 中文字符 | PASS | 315 |
| 五（三）2 ≤300 中文字符 | PASS | 97 |
| 表4 第1轮提示词 ≤50 字 | PASS | 32 字：按契约§4/§5实现知识库、风险… |
| 表4 第2轮提示词 ≤50 字 | PASS | 33 字：按Q3评审R1-R5修复关闭/指… |
| 表4 第3轮提示词 ≤50 字 | PASS | 27 字：修复D1-D3：时间戳/进度索引… |
| 无 TODO/XXX/待填 占位符 | PASS | [] |
| 无遗留答题空行（34 个全角空格） | PASS | 0 |
| 5 张截图文件均存在且可解码 | PASS |  |
| 5 条图注均含来源、时间、会话 ID 与文件名 | PASS | 5 |
| 关键提交号/数字均出现在文档中 | PASS | [] |
| 标题数 = 36（模板 34 + 附录 2） | PASS | 36 |
| 含章节：一、实验基本信息 | PASS |  |
| 含章节：九、提交要求与学术规范 | PASS |  |
| 含章节：附录　AI 对话记录截图 | PASS |  |

## 5. 引用数据清单（报告 → evidence）

| 报告数据 | evidence 来源 |
|---|---|
| 源码 182 文件/17,147 有效行；贡献 74 文件/+13,738 行 | evidence/acceptance/source-metrics.log |
| 后端 122 passed/1 skipped；覆盖率 69%（1786/2592，42 文件） | evidence/acceptance/backend-tests.log、coverage-final.json |
| 前端 build 17.62 s、lint 0/0 | evidence/acceptance/frontend-build.log、frontend-lint.log |
| 构建 87.72 s / 521 条目 / 2,256,994 B / SHA 2BE62535…（含 backend/.coverage） | evidence/build/final-build.md §0.1、evidence/acceptance/summary.md（Q4 验收时点干净重建（2026-11-29 18:38）） |
| _process_video 154/97/CC15 → 54/44/CC6 | evidence/refactor/metrics.md |
| 依赖 25 直接/542 唯一/517 传递；npm 22（0 critical/15 high/4 moderate/3 low）、pip 8 包/156 条 | evidence/deps/report-data.md、npm-audit.json、pip-audit.json |
| Dependabot axios 1.21.1 合并（25→22，critical 0） | evidence/deps/dependabot-pr.md、build/final-build.md §5 |
| AI 文档 20 项/13 错/65%（分项 60/62.5/66.7/75%） | evidence/docs/ai-consistency.md |
| check_docs 16 文件/50 链接/193 标题/44 代码块/2 workflow | evidence/docs/logs/check-docs.log、evidence/acceptance/check-docs.log |
| 审查 人工 5（1 blocker/1 high/3 medium）/AI 9（7 有效/2 误报）/静态 143；重合度 62.5%/11.1%/10.0%/9.1% | evidence/review/comparison.md |
| R1–R5 全关闭；复现 4 passed、工单 31 passed | evidence/review/rereview.md、evidence/acceptance/rereview-*.log |
| DeepSeek 2929.5 ms/393 字/1008 tokens；降级 278 字 | evidence/acceptance/llm-live.json、domain-smoke.log |
| 知识库 27 条、四级风险 98 分、5 分支、6 部分、4 角色 | evidence/acceptance/domain-smoke.log、acceptance.md §2–§4 |
| 提交号（重写后） | evidence/security/commit-map.json、evidence/acceptance/summary.md |

## 6. 未填 / 待确认项（如实列出）

1. **封面**：学号、班级、指导教师、实验学期、实验日期、成绩按任务要求留空；姓名填“宋英豪”。
2. **表19 小组分工**：两行“学号”未提供，留空；工作量占比 50%/50% 为**默认均分**，组员可改。
3. **表22 AI 生成占比**为标注“约”的主观估计（70/80/60/75/80%），依据为人工修正项数与抽查错误率，未做行级精确统计；已在附录 B 说明。
4. **构建数据口径**：表 8/表 18/§7.5 使用Q4 验收时点干净重建（2026-11-29 18:38）干净重建（87.72 s、521 条目、2,256,994 B、SHA 2BE62535…），表 8 的“增量”列在最终态未单独计时，标“—”并以 final-build §0/§3 与 artifact-compare 说明两次构建一致性；若 build 后续更新 final-build.md，需同步替换。
5. **截图**：截屏时已裁剪左侧会话列表（去除个人信息），报告未再编辑；原始会话日志哈希见 evidence/screenshots/README.md。
6. **模板缺号**：模板题注从“表20”直接跳到“表22”，报告保持原编号未新增“表21”。
7. **附录 B** 为本次新增的数据对照表（非模板表格），用于满足“数字来自 evidence、附出处”的要求。
