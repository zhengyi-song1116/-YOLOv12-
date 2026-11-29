# t15 独立验收摘要（供报告直接引用）

- 验收人：qa；时间：2026-11-29 18:32–18:50；HEAD `8ec13e6`。
- 结论：**PASS（有条件）**；三个创新点、工单闭环、R1–R5 复审、测试/覆盖率/前端/build/video/API 全部通过；**无阻断问题**；4 项非阻断不一致（§3，交 docs/build 修正）。
- 完整记录：`evidence/acceptance/acceptance.md`；复审：`evidence/review/rereview.md`。

## 1. 关键验收结果（均可复跑）

| 项 | 实测结果 | 证据 |
|---|---|---|
| 知识库 | 27 条；model_labels 并集 50 ≥ 46；契约 12 标签全映射；中文/英文/大小写/空格/下划线检索全命中；sources 齐全 | `domain-smoke.log`（40/40 PASS） |
| 四级风险 | low/medium/high/severe 均出现；零检出 low/0；严重场景 98 分，原因含 46 头、阈值 22、2.1 倍、+158%、12/18/31、分蘖期 1.2、28℃/85% | 同上 §B |
| 5 类分支 | standard / low_confidence / kb_missing / multi_pest / sudden_rise 全部按契约触发与约束（低置信首条要求农技确认、kb_missing 首条采样送检、多害虫优先级、突增显式趋势） | 同上 §C |
| 6 部分卡 + 4 角色 | 6 个 section 齐全；固定 disclaimer；farmer 4 部分/brief、operator 5 部分+field_tasks、expert 6 部分+因子/趋势/来源、admin +admin_notes | 同上 §D |
| DeepSeek live | `status=llm`，deepseek-chat，**2929.5 ms / 393 字 / 1008 tokens**（t2 时点 3498.22 ms/408 字）；**无具体农药名称/剂量（正则 0 命中）**，内容逐句映射知识库；sources 来自规则引擎 | `llm-live.json`、`llm-live.log` |
| 模板降级 | 无 Key → `fallback_no_key`/`template`，notes 278 字；异常 → `fallback_error`（单测覆盖） | `domain-smoke.log` §E；`tests/domain/test_llm_advisor.py` |
| 工单闭环 | 创建→指派(+24h)→复核→照片→关闭→统计：completion_rate=1.0、improved=1、alert 派生 closed；非指派人关闭 403、无照片关闭 400 | `domain-smoke.log` §F；`rereview-workorder-tests.log`（31 passed） |
| R1–R5 复审 | 5/5 关闭；Q3 复现 **4 passed**；复审后未关闭缺陷 **0**，新增 blocker/high **0** | `rereview.md`、`rereview-repro.log` |
| 后端测试 | **122 passed / 1 skipped / 16 warnings / 71.76s**，exit 0；`test_defects.py` **8 passed** | `backend-tests.log`、`test-defects.log` |
| 覆盖率 | **69%（1786/2592，42 文件）**；`domain/work_order.py` 94%；video 49%、video_pipeline 77% | `coverage-final.json` |
| 前端 | `npm run build` exit 0（17.62s，主 JS 2,120.61 kB/gzip 624.84 kB）；`npm run lint` 0/0 | `frontend-build.log`、`frontend-lint.log` |
| build.ps1 | 全流程 exit 0，**87.72s**（clean .15/compile 27.72/test 57.39/package 2.42）；干净 zip **2,256,994 B / 521 条目 / SHA 2BE62535…** | `build-run-2.log`、`dist/yolopest-1.0.0.zip` |
| Redis + 视频 | ping **1.7 ms**；真实任务 **completed 2.90s**，30 帧/30 结果，时间戳 0/33/66/100/133；标注 webm 4,680 B/30 帧可解码 | `video-smoke.log` |
| API 冒烟 | 56 routes；15 个新增端点全部存在；健康 200；无 token 三接口 401 | `api-smoke.log` |
| 安全/校验 | `scripts/verify.ps1` **42/42 exit 0**；工作区+历史 Key 扫描 0 命中 | `verify.log`、`verify-final.log` |

## 2. 报告数字速查（与 evidence 一致）

- 源码规模（本次新口径）：**182 文件 / 17,147 有效行**（backend/app 50/4757、frontend/src 128/11844、backend/scripts 4/546）；加构建脚本 184/17,618；测试另 15/2,190；满足“≥10 文件、≥800 行”。
- 团队贡献：代码类 **74 文件 / +13,738 行**（backend/app 20/+3839、tests 14/+2630、frontend 34/+6146、scripts/ci 6/+1123）。
- 复杂度：`_process_video` 154 行/97 有效/CC15 → **54/44/CC6**；重复块 0；通过率 122/123=99.19%。
- 依赖：直接 **25**、唯一包 **542**、传递 **517**、深度 **9**、节点 1386；npm 漏洞升级后 **22**（0 critical/15 high/4 moderate/3 low）；pip-audit **87 包/8 有漏洞/156 条**；许可证 484 包/GPL 0。
- 审查：人工 **5**（1 blocker/1 high/3 medium）、AI **9**（7 有效/2 误报）、静态 **143** 原始告警/1 条高价值信号；人工↔AI Jaccard **62.5%**、人工↔静态 **11.1%**、AI↔静态 **10.0%**、三方 **9.1%**；R1–R5 修复后未关闭 **0**。
- 文档：AI 一致性 **20 项/13 错=65%**（初查 12/20=60%，修正复核 13/13）；check_docs **16 MD/50 链接/193 标题/44 代码块/2 workflow/0 错误**；IMPORTANCE 197 字。
- 测试：**122 passed/1 skipped**（t14/t15 一致；README 已写 122）。

## 3. 需修正的不一致（非阻断）

1. **I1 docs**：`CHANGELOG.md:20`、`evidence/docs/final-check.md:14/18/27/74` 仍写 **120 passed**；最终为 **122**（README 已正确）。报告请引用 122，docs 需更新或标注时点。
2. **I2 build**：t14 最终 zip（534 条目/8C22BBC5…）含 **13 张测试生成处置照片**（`backend/app/static/disposal/**`）；t15 清理后重建为 **521 条目/2BE62535…**，剔除照片后与 t14 521/521 条目名一致（仅 README/BUILD-INFO 不同）。建议 build.ps1 排除 disposal 目录；报告用干净产物口径。
3. **I3 build/docs**：构建数字不可混用（t14 91.68s/534/8C22 vs t15 87.72s/521/2BE6；zip SHA 因 BUILD-INFO 天然不同）；报告表 8/§7.5 选一组并注明时点，复现性用 artifact-compare 说明。
4. **I4 docs**：check_docs 标题数本次 193 vs t13 记录 192（差 1）；报告引用最新 193 或 docs 复核统一。

## 4. 限制

- CI 无远端未实跑；Docker 未验证；Key 需轮换；LLM 延迟/长度随时点波动；API 覆盖率 48% 为 TestClient 线程统计口径（全量 69%）。
