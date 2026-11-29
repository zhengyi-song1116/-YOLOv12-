"""生成 report/template.json：解析《第五章 综合实验报告》模板的结构、表格待填单元与文字题字数要求。

只读取模板副本，不修改模板；全部结论来自 python-docx 实际解析结果。
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

TEMPLATE = Path(r"D:\dsstudy\yolopest\report\template\第五章 综合实验报告.docx")
OUT = Path(r"D:\dsstudy\yolopest\report\template.json")

# 文档内 22 个 docx 表格的语义、题注、负责人与数据来源（按 docx 表格顺序）。
# 注意：模板题注编号从“表1”开始，且“表21”缺号，AI 使用声明直接编为“表22”。
TABLE_META: dict[int, dict] = {
    1: dict(
        label="封面信息表",
        caption_para=None,
        purpose="封面：姓名、学号、专业、班级、指导教师、实验学期、实验日期、成绩",
        owner="report（本人提供）",
        task="t16 / 需人工提供",
        sources=["人工填写：学生本人学籍信息"],
        gap="姓名、学号、班级、指导教师、实验学期、实验日期需本人在 t16 填写时提供；成绩由教师填写",
        fill_note="专业已预填“计算机应用技术”；学期与日期为行内空白，需按实际学期填写",
    ),
    2: dict(
        label="表1",
        caption_para=12,
        purpose="实验基本信息（实验名称/课程/章节/类型/学时/分组/对象/先修知识）",
        owner="report",
        task="t6（已解析）/ t16 原样保留",
        sources=["模板预填，无需实测数据"],
        gap="无",
        fill_note="8 行全部为模板固定信息，不填数字；实验对象在“四、实验准备与总体要求”呼应",
    ),
    3: dict(
        label="表2",
        caption_para=22,
        purpose="实验环境与工具清单（硬件、OS、语言运行时、构建工具、Git、测试框架、静态分析、依赖治理、CI、AI 工具、文档工具）",
        owner="build",
        task="t4（构建/依赖/CI 版本）+ t1（环境基线）",
        sources=[
            "docs/ENVIRONMENT.md（Python 3.11.17、pytest 9.2.0、FastAPI 0.115.11、PostgreSQL 17.11、Redis 5.0.7、Node v22.22.1/npm 10.9.4 实测）",
            "evidence/env/env-probe.json、evidence/env/environment-probe.md、evidence/env/probe-run.log",
            "evidence/build/baseline.md 与 evidence/build/logs/（构建工具与耗时）",
            "t4 证据：CI 平台（GitHub Actions）、静态分析（eslint/tsc）版本",
        ],
        gap="CI 平台与静态分析工具版本需等 t4 落地 workflows 后才有实测值；硬件 CPU/内存需本机实测（t16 采集）",
        fill_note="13 行；行内空白（CPU/内存 GB、Git 版本）为部分填充，其余空单元格整格填写",
    ),
    4: dict(
        label="表3",
        caption_para=27,
        purpose="项目仓库基线要求（10+ 源文件、800+ 有效代码行、单元测试、第三方依赖、可构建入口、可改进代码）",
        owner="report",
        task="t6 解析 / t16 原样保留",
        sources=["模板给定要求；实测核验数据在表18/表20 与 evidence/build、evidence/deps 中体现"],
        gap="无（本表是要求清单，非数据表）",
        fill_note="6 行全部为模板固定要求，不做填充；核验结果写入正文与表18",
    ),
    5: dict(
        label="表4",
        caption_para=42,
        purpose="AI 代码生成与人工修正记录（3 轮提示词 + 终版采纳/修改行数）",
        owner="backend",
        task="t2（B1 知识库/风险引擎/处置卡/工单）",
        sources=[
            "evidence/ai/prompts-*.md（逐轮提示词与输出差异，待 t2 产出）",
            "evidence/ai/manual-fixes.md（人工修改点与四类归因，待 t2 产出）",
            "git diff / 提交记录（修改行数）",
        ],
        gap="全部数据依赖 t2 实际迭代记录；当前 evidence/ai/ 仅有 .gitkeep，不得预填",
        fill_note="第1-3轮：提示词要点（≤50字）/输出摘要/采纳情况/修改内容；终版行写“入库提交：<sha>”“修改行数：N 行”",
    ),
    6: dict(
        label="表5",
        caption_para=46,
        purpose="AI 代码解释核对表（≥2 处 AI 解释与源码不符或遗漏）",
        owner="qa",
        task="t5（Q1 调用链核对与 AI 偏差）",
        sources=["evidence/analysis/call-chain-firstpass.md（已存在，4849B）", "evidence/analysis/ai-deviations.md（t5 产出）", "evidence/analysis/call-chain.mmd（Mermaid 调用图）"],
        gap="表内 4 行需 t5 定稿的偏差条目；首行已有初稿证据但需 t5 完成后引用具体源码行号",
        fill_note="4 行；第 3 列为“准确／不准确”二选一；需引用源码文件:行号",
    ),
    7: dict(
        label="表6",
        caption_para=49,
        purpose="缺陷定位与修复记录 D1 逻辑 / D2 并发资源 / D3 边界异常",
        owner="backend + qa",
        task="t7（B2 植入可复现缺陷）、t8（Q2 最小复现与 AI 定位）、t9（B3 修复与回归）",
        sources=["evidence/debug/D1-*.md、D2-*.md、D3-*.md（t8）", "evidence/debug/regression-before-after.log（t9）", "backend/tests/test_defects.py"],
        gap="D1-D3 尚未构造（t7 未开始），三行数据必须等 t7/t8/t9",
        fill_note="3 行 × 5 个空列；须含最小复现命令与 AI 首轮假设是否被证伪",
    ),
    8: dict(
        label="表7",
        caption_para=53,
        purpose="重构前后可维护性度量对比（圈复杂度、方法长度、重复率、测试通过率/覆盖率、可读性评分）",
        owner="backend",
        task="t7（重构前度量）、t9（重构后度量）",
        sources=["evidence/analysis/complexity-before.json（t7）", "evidence/analysis/complexity-after.json（t9）", "evidence/test/coverage.json（pytest-cov）", "backend/app/services/video_pipeline.py 的 _process_video"],
        gap="重构前后两组数字均未产生（t7/t9 未开始），必须实测，禁止估值",
        fill_note="5 行 × 3 列；须注明统计口径（复杂度是否计入分支与异常路径）",
    ),
    9: dict(
        label="表8",
        caption_para=59,
        purpose="构建目标与耗时记录（clean/compile/test/package/一键全流程，首次与增量耗时、产物路径）",
        owner="build",
        task="t4（脚本与首轮计时）→ t14（M3 最终可复现构建，报告引用 final 数据）",
        sources=["evidence/build/build-targets.md、evidence/build/logs/*.log", "evidence/build/repro-*.md（t14 两次构建校验值/大小）", "scripts/build.ps1 输出"],
        gap="报告表格必须引用 t14 的干净环境重建数据（含两次构建产物哈希/大小），t4 数据仅作初值；一键全流程耗时不可早填",
        fill_note="6 行；clean 行的增量耗时与产物路径为模板固定“—”；其余空单元格填命令/秒/路径",
    ),
    10: dict(
        label="表9",
        caption_para=63,
        purpose="构建系统比较（本项目 vs 对比系统，≥5 维度）",
        owner="build",
        task="t4（M2 构建系统比较）",
        sources=["evidence/build/build-system-comparison.md（t4）", "npm/pnpm 实测命令输出"],
        gap="需 t4 选定对比系统（npm vs pnpm 或 Make vs CMake）并给出实测依据",
        fill_note="6 行 × 3 列；末行“适用规模与选型结论”须给结论而非特性清单",
    ),
    11: dict(
        label="表10",
        caption_para=66,
        purpose="依赖清单与风险处置（名称/版本/直接或传递/许可/漏洞编号与级别/处置理由）",
        owner="build",
        task="t4（M2 依赖树与漏洞扫描）",
        sources=["evidence/deps/dependency-tree.txt", "evidence/deps/pip-audit.json、npm-audit.json", "evidence/deps/licenses.md"],
        gap="漏洞编号与级别须来自真实扫描输出（npm audit --registry=https://registry.npmjs.org、pip-audit），t4 未产出前不得填",
        fill_note="4 行；第 3 列“直接／传递”已预填，其余空单元格填写；处置须写升级/排除/替换/接受风险之一",
    ),
    12: dict(
        label="表11",
        caption_para=70,
        purpose="依赖自动更新配置与运行结果（生态与目录、频率、PR 上限与分组、忽略规则、首次 PR 内容与结果）",
        owner="build",
        task="t4（M2 Dependabot/Renovate 配置与触发）",
        sources=[".github/dependabot.yml（t4）", "evidence/deps/dependabot-pr-*.md + 截图（t4）"],
        gap="首次自动 PR 内容与合并/暂缓结论需 t4 实际触发",
        fill_note="5 行 × 2 列；来源列已固定为配置项名称",
    ),
    13: dict(
        label="表12",
        caption_para=76,
        purpose="读者类型与文档需求分析（初次使用者/新加入开发者/维护运维人员）",
        owner="docs",
        task="t12（D1 文档工程）",
        sources=["evidence/docs/readers-analysis.md（t12）", "README.md 现状（docs 负责）"],
        gap="三类读者的“现有文档缺口”需 t12 修订前后对比",
        fill_note="3 行 × 4 列",
    ),
    14: dict(
        label="表13",
        caption_para=82,
        purpose="文档即代码落地情况（同仓库、同 PR、API 注解生成、CI 检查、示例可验证）",
        owner="docs + build",
        task="t12（D1）、t13（D2 复核）",
        sources=["evidence/docs/docs-as-code.md（t12）", ".github/workflows/docs-check.yml 与 scripts/check_docs.py 输出（t12，可能需要 build 配合）"],
        gap="CI 文档检查是否落地取决于 t12 与 t4 的 workflow 归属；未落地项必须如实写原因",
        fill_note="5 行；第 2 列“已落地／部分落地／未落地”三选一；其余空单元格填写",
    ),
    15: dict(
        label="表14",
        caption_para=85,
        purpose="AI 生成文档一致性校验（四类错误 + 合计，抽查≥10 处）",
        owner="docs",
        task="t12（D1 生成与抽查）、t13（D2 复核）",
        sources=["evidence/docs/ai-doc-check.md（逐项核对表）", "evidence/docs/ai-doc-sample.md（AI 初稿）"],
        gap="抽查项数与错误比例必须来自 t12/t13 的逐项核对记录；合计行比例需重算（不得简单平均）",
        fill_note="6 行；第 5 列为举例；合计行需与上面各行可加总",
    ),
    16: dict(
        label="表15",
        caption_para=91,
        purpose="代码审查流程执行记录（提交粒度/PR 描述/时限/方式/分级/闭环）",
        owner="qa",
        task="t10（Q3 代码评审 PR 与流程记录）",
        sources=["evidence/review/pr-description.md（t10）", "evidence/review/timeline.md", "GitHub PR 页面截图"],
        gap="审查流程的 6 个环节均需 t10 真实执行后填写（含 24 小时首轮意见时限）",
        fill_note="6 行 × 1 列",
    ),
    17: dict(
        label="表16",
        caption_para=94,
        purpose="审查意见记录表 R1-R5（位置/问题/级别/影响/修改结果）",
        owner="qa + backend",
        task="t10（Q3 提意见）、t11（B4 修复并复审）",
        sources=["evidence/review/findings-R1-R5.md（t10）", "evidence/review/recheck.md（t11 复审）", "PR 评论截图"],
        gap="R1-R5 的“修改结果（已修复/暂缓）”需 t11 复审后确定；至少 1 条阻断/严重",
        fill_note="5 行 × 4 空列；第 4 列级别四选一；第 6 列结果二选一",
    ),
    18: dict(
        label="表17",
        caption_para=97,
        purpose="人工/静态分析/AI 审查结果对比与重合度",
        owner="qa",
        task="t10（三方运行）、t11（复审后统计）",
        sources=["evidence/review/three-way-comparison.md", "evidence/review/static-analysis.log", "evidence/review/ai-review.md"],
        gap="重合度=双方均发现数/合并后总数，必须 t11 关闭意见后重算；误报数需人工确认",
        fill_note="4 行；末行重合度为行内百分比填空（模板“重合度：      %”）",
    ),
    19: dict(
        label="表18",
        caption_para=102,
        purpose="任务完成情况汇总（四任务产出、关键数据、仓库提交号、完成状态）",
        owner="report",
        task="t16 汇总，数据来自 t14/t15",
        sources=["evidence/acceptance/report-data.json（t15 汇总）", "git log（最终提交号）", "evidence/test/coverage.json", "evidence/build/*"],
        gap="必须等 t14（M3 最终构建与提交）与 t15（Q4 验收数据汇总）后才能填提交号与终值；覆盖率/复杂度取 t9 终值",
        fill_note="4 行；第 3 列行内百分比/箭头填空；第 4 列提交号；第 5 列完成/部分完成",
    ),
    20: dict(
        label="表19",
        caption_para=104,
        purpose="小组分工与工作量（2 人：姓名、学号、承担任务、具体工作内容、工作量占比）",
        owner="report（本人提供）",
        task="t16 / 需人工提供",
        sources=["人工提供：小组成员姓名、学号、分工与工作量占比"],
        gap="姓名/学号/占比需本人确认；报告要求两名成员独立撰写，不得雷同",
        fill_note="2 行；占比列已预填“%”，补数字",
    ),
    21: dict(
        label="表20",
        caption_para=107,
        purpose="过程证据清单 E1-E6（构建日志、测试覆盖率、依赖与漏洞、自动 PR、调用图、审查意见）",
        owner="report",
        task="t16 汇总，路径来自 t15",
        sources=["evidence/build/logs/", "evidence/test/", "evidence/deps/", "evidence/analysis/call-chain.mmd", "evidence/review/"],
        gap="E1-E6 必须在 t15 验收时逐项确认存在才可引用；建议填仓库相对路径",
        fill_note="6 行 × 1 空列（存放位置或截图编号）",
    ),
    22: dict(
        label="表22",
        caption_para=158,
        purpose="AI 使用声明（五个环节的工具与版本、用途、生成占比、本人验证工作）",
        owner="report",
        task="t16 汇总，依据 evidence/ai 与各成员 AI 使用记录",
        sources=["各成员 AI 对话/会话记录摘要", "evidence/ai/（t2 提示词记录）", "evidence/review/ai-review.md（AI 审查记录）"],
        gap="生成占比需按“AI 生成后经人工修改的行数/总行数”等口径计算，必须在 t15 前汇总；不得凭印象给百分比",
        fill_note="5 行 × 4 列；占比列已预填“%”",
    ),
}

# 不需要填写的表：表1 实验基本信息（T2）与 表3 仓库基线要求（T4）为模板固定内容
NO_FILL_TABLES = {2, 4}

# 各表的标识列（行标题/序号/编号），即使含全角空格也不属于待填单元格
LABEL_COLS: dict[int, set[int]] = {
    1: {0},   # 封面字段名
    3: {0},   # 表2 类别
    5: {0},   # 表4 轮次
    7: {0},   # 表6 编号 D1-D3
    8: {0},   # 表7 度量指标
    9: {0},   # 表8 构建目标
    10: {0},  # 表9 比较维度
    13: {0},  # 表12 读者类型
    14: {0},  # 表13 实践项
    15: {0},  # 表14 错误类型
    16: {0, 1},  # 表15 环节/要求
    17: {0},  # 表16 编号 R1-R5
    18: {0},  # 表17 审查来源
    19: {0, 1},  # 表18 任务/主要产出
    21: {0, 1, 2},  # 表20 证据编号/内容/对应任务
    22: {0},  # 表22 使用环节
}

# 选项型单元格：只保留实际结论，删除未选项
CHOICE_TOKENS = (
    "全采纳",
    "部分采纳",
    "未采纳",
    "准确",
    "不准确",
    "完成",
    "部分完成",
    "阻断",
    "严重",
    "建议",
    "提示",
    "已修复",
    "暂缓",
    "已落地",
    "部分落地",
    "未落地",
    "合并",
    "关闭",
)
INLINE_PAT = re.compile(r"(　|\s{2,}|：\s*$|→)")

# 少数单元格的填写方式需要人工判定，避免启发式误判
CELL_OVERRIDES: dict[tuple[int, int, int], dict] = {
    (2, 0, 1): dict(kind="fixed"),  # 表1 实验名称
    (3, 1, 2): dict(kind="inline", hint="CPU 核数/型号 + 内存 GB"),
    (3, 5, 2): dict(kind="empty", hint="Git 版本号"),
    (1, 5, 1): dict(kind="inline", hint="20XX—20XX 学年第 X 学期"),
    (1, 6, 1): dict(kind="inline", hint="年 月 日"),
    (19, 1, 2): dict(kind="inline", hint="覆盖率 X%；复杂度 A → B"),
    (19, 2, 2): dict(kind="inline", hint="首次构建 X s；依赖 N 个；漏洞 M 个"),
    (19, 3, 2): dict(kind="inline", hint="文档 N 份；AI 校验错误率 X%"),
    (19, 4, 2): dict(kind="inline", hint="意见 N 条；重合度 X%"),
    (5, 4, 3): dict(kind="inline", hint="入库提交：<sha>"),
    (5, 4, 4): dict(kind="inline", hint="修改行数：N 行"),
    (18, 4, 4): dict(kind="inline", hint="重合度：X%"),
    (22, 1, 4): dict(kind="percent", hint="生成内容占比（约）"),
}

def iter_blocks(doc: Document):
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


def para_no_map(doc: Document) -> dict[int, int]:
    """xml 元素 id -> 段落序号（1 起）。"""
    mapping = {}
    n = 0
    for block in iter_blocks(doc):
        if isinstance(block, Paragraph):
            n += 1
            mapping[id(block._p)] = n
    return mapping


def cell_info(cell, r: int, c: int) -> dict:
    paras = cell.paragraphs
    text = "\n".join(p.text for p in paras).strip("\n")
    runs = [r.text for p in paras for r in p.runs]
    tcPr = cell._tc.tcPr
    span = None
    vmerge = None
    if tcPr is not None:
        grid = tcPr.find(qn("w:gridSpan"))
        if grid is not None:
            span = int(grid.get(qn("w:val")))
        vm = tcPr.find(qn("w:vMerge"))
        if vm is not None:
            vmerge = vm.get(qn("w:val")) or "continue"
    align = paras[0].alignment if paras else None
    return {
        "r": r,
        "c": c,
        "text": text,
        "empty": text.strip() == "",
        "runs": runs,
        "bold": any(bool(r.bold) for p in paras for r in p.runs),
        "align": align.name if isinstance(align, WD_ALIGN_PARAGRAPH) else (align.name if hasattr(align, "name") else str(align)),
        "grid_span": span,
        "v_merge": vmerge,
    }


def classify(table_no: int, cell: dict, header: bool) -> dict:
    ov = CELL_OVERRIDES.get((table_no, cell["r"], cell["c"]))
    text = cell["text"]
    if table_no in NO_FILL_TABLES or header:
        return {"kind": "fixed", "fill_required": False, "hint": "表头/模板固定内容"}
    if ov is not None:
        kind = ov["kind"]
        if kind == "fixed":
            return {"kind": "fixed", "fill_required": False, "hint": ov.get("hint", "")}
        return {"kind": kind, "fill_required": True, "hint": ov.get("hint", "")}
    if cell["empty"]:
        return {"kind": "empty", "fill_required": True, "hint": ""}
    if text.strip() == "%":
        return {"kind": "percent", "fill_required": True, "hint": "百分比数字"}
    if cell["c"] in LABEL_COLS.get(table_no, set()):
        return {"kind": "fixed", "fill_required": False, "hint": "标识列"}
    if all(tok in text for tok in ("／",)) and any(tok in text for tok in CHOICE_TOKENS):
        return {"kind": "choice", "fill_required": True, "hint": "按“／”分隔的选项择一保留"}
    if INLINE_PAT.search(text):
        return {"kind": "inline", "fill_required": True, "hint": "保留模板文字，仅填空格"}
    return {"kind": "fixed", "fill_required": False, "hint": ""}


def build() -> dict:
    doc = Document(str(TEMPLATE))
    blocks = list(iter_blocks(doc))
    pno = para_no_map(doc)

    paragraphs = []
    headings = []
    answer_slots = []
    for block in blocks:
        if not isinstance(block, Paragraph):
            continue
        n = pno[id(block._p)]
        text = block.text
        style = block.style.name if block.style is not None else ""
        rec = {"para_no": n, "style": style, "text": text}
        paragraphs.append(rec)
        if style.startswith("Heading"):
            headings.append(
                {"para_no": n, "level": int(style.split()[-1]), "text": text}
            )
        stripped = text.strip()
        if stripped == "" and ("　" in text) and len(text) >= 10:
            answer_slots.append({"para_no": n, "chars": len(text)})

    # 题号归属：把答题空行归到最近的题号（题干形如“1. ”…“5. ”）；八、实验总结 归为 S8
    question_of_slot: dict[int, str] = {}
    current = None
    for rec in paragraphs:
        stripped_text = rec["text"].strip()
        if rec["style"].startswith("Heading") and stripped_text.startswith("八、"):
            current = "S8"
        elif rec["style"].startswith("Heading") and stripped_text.startswith(("六、", "七、", "九、")):
            current = None
        elif re.match(r"^\d+\.\s", stripped_text) and rec["style"] == "Normal":
            current = stripped_text.split(".")[0].strip()
        if any(s["para_no"] == rec["para_no"] for s in answer_slots):
            question_of_slot[rec["para_no"]] = current or "S8"
    for s in answer_slots:
        s["group"] = question_of_slot.get(s["para_no"], "")

    tables = []
    for ti, table in enumerate(doc.tables, start=1):
        meta = TABLE_META[ti]
        rows = []
        for ri, row in enumerate(table.rows):
            cells = [cell_info(cell, ri, ci) for ci, cell in enumerate(row.cells)]
            rows.append(cells)
        fill_cells = []
        header_row = [c["text"] for c in rows[0]]
        for ri, cells in enumerate(rows):
            for cell in cells:
                cls = classify(ti, cell, header=(ri == 0))
                cell.update(cls)
                cell["cell_id"] = f"T{ti}.R{ri}C{cell['c']}"
                if cls["fill_required"] and not cls["hint"]:
                    col_name = header_row[cell["c"]] if cell["c"] < len(header_row) else ""
                    cls["hint"] = f"按列“{col_name}”填写"
                    cell["hint"] = cls["hint"]
                if cls["fill_required"]:
                    fill_cells.append(
                        {
                            "cell_id": cell["cell_id"],
                            "r": ri,
                            "c": cell["c"],
                            "kind": cls["kind"],
                            "current": cell["text"],
                            "hint": cls["hint"],
                        }
                    )
        cap = None
        if meta["caption_para"]:
            cap = next((p for p in paragraphs if p["para_no"] == meta["caption_para"]), None)
        tables.append(
            {
                "docx_table_index": ti,
                "id": f"T{ti}",
                "label": meta["label"],
                "caption": cap["text"] if cap else None,
                "caption_para": meta["caption_para"],
                "purpose": meta["purpose"],
                "rows": len(rows),
                "cols": len(table.columns),
                "header": [c["text"] for c in rows[0]],
                "fill_cell_count": sum(1 for r in rows for c in r if c["fill_required"]),
                "fill_cells": [
                    {
                        "cell_id": f"T{ti}.R{r}C{c['c']}",
                        "kind": c["kind"],
                        "current": c["text"],
                        "hint": c["hint"],
                    }
                    for r, rows2 in enumerate(rows)
                    for c in rows2
                    if c["fill_required"]
                ],
                "cells": rows,
                "owner": meta["owner"],
                "task": meta["task"],
                "sources": meta["sources"],
                "gap": meta["gap"],
                "fill_note": meta["fill_note"],
            }
        )

    word_rules = [
        {
            "id": "S7",
            "title": "七、问题分析与思考 5 题",
            "requirement": "每题不少于 150 字（模板原文）",
            "min_chars": 150,
            "max_chars": None,
            "count_unit": "中文字符数（不含标点、空格、换行）",
            "items": [
                {"q": "7.1", "prompt_para": 110, "hint_para": 111, "slot_paras": [112, 113, 114, 115],
                 "topic": "AI 生成代码最不可靠的问题类型与需求描述调整", "data": "表4（t2）"},
                {"q": "7.2", "prompt_para": 116, "hint_para": 117, "slot_paras": [118, 119, 120, 121],
                 "topic": "依赖冲突与漏洞处置顺序（本项目某依赖为例）", "data": "表10/表11（t4）"},
                {"q": "7.3", "prompt_para": 122, "hint_para": 123, "slot_paras": [124, 125, 126, 127],
                 "topic": "文档即代码的阻力与 10 人团队推行第一步", "data": "表13（t12）、README/ADR（t13）"},
                {"q": "7.4", "prompt_para": 128, "hint_para": 129, "slot_paras": [130, 131, 132, 133],
                 "topic": "人工审查与 AI 审查重合度的含义与分工规则", "data": "表17（t10/t11）"},
                {"q": "7.5", "prompt_para": 134, "hint_para": 135, "slot_paras": [136, 137, 138, 139],
                 "topic": "构建可复现性与他人失败的最可能三个原因", "data": "表8（t14）、evidence/build/repro-*.md"},
            ],
            "note": "5 个答题区各 4 个空白段落（模板预留），t16 按题覆盖；不得压缩为一题一段",
        },
        {
            "id": "S8",
            "title": "八、实验总结",
            "requirement": "300 至 500 字（模板原文），须回答三点：四主题关联、收益最明显的工具及数据依据、短板与后续安排",
            "min_chars": 300,
            "max_chars": 500,
            "count_unit": "中文字符数（不含标点、空格、换行）",
            "slot_paras": [143, 144, 145, 146, 147, 148, 149, 150],
            "data": "表18（t15）+ 各任务终值",
            "note": "8 个空白段落；超 500 字或不足 300 字均不合规，t16 需自检字数",
        },
        {
            "id": "S5-3-2",
            "title": "五（三）2 文档重要性论证",
            "requirement": "不超过 300 字（模板原文），须指向本项目具体位置或场景",
            "min_chars": None,
            "max_chars": 300,
            "count_unit": "中文字符数（不含标点、空格、换行）",
            "slot_paras": [],
            "missing_slot": True,
            "data": "表12（t12）、README/部署文档现状",
            "note": "模板在 P079 要求段后直接进入 P080 小标题，没有预留答题段；t16 需在 P079 后插入一个正文段落再写入",
        },
        {
            "id": "T5-1",
            "title": "表4 提示词要点列",
            "requirement": "每轮提示词要点不超过 50 字（模板表头原文）",
            "min_chars": None,
            "max_chars": 50,
            "count_unit": "字符数",
            "cells": ["T5.R1C1", "T5.R2C1", "T5.R3C1"],
            "note": "超出 50 字即不合规；摘录要点而非整段提示词",
        },
    ]

    # 五、实验内容与要求 中的量化门槛（正文，不进表格）
    numeric_requirements = [
        {"id": "N1", "para_no": 40, "requirement": "需求说明≥6 项：功能目标/输入/输出/边界异常/性能或体量约束/验收标准"},
        {"id": "N2", "para_no": 41, "requirement": "提示词≥3 轮，每轮只调一个变量；新增代码行覆盖率≥70%；人工修改归为四类之一"},
        {"id": "N3", "para_no": 45, "requirement": "AI 代码理解偏差≥2 处"},
        {"id": "N4", "para_no": 48, "requirement": "缺陷 3 个（逻辑/并发资源/边界异常），≥1 例 AI 首轮定位错误"},
        {"id": "N5", "para_no": 52, "requirement": "重构方法圈复杂度≥10 或长度≥80 行，行为不变"},
        {"id": "N6", "para_no": 58, "requirement": "构建脚本四目标（清理/编译/测试/打包）+ 一键全流程，失败即中止"},
        {"id": "N7", "para_no": 60, "requirement": "未参与开发环境重建一次，比对两次产物校验值或大小"},
        {"id": "N8", "para_no": 62, "requirement": "构建系统比较≥5 维度并给选型结论"},
        {"id": "N9", "para_no": 65, "requirement": "完整依赖树、直接/传递依赖计数、许可风险、漏洞扫描与处置意见"},
        {"id": "N10", "para_no": 69, "requirement": "Dependabot/Renovate 五项配置 + 至少一次自动 PR"},
        {"id": "N11", "para_no": 75, "requirement": "≥3 类读者"},
        {"id": "N12", "para_no": 77, "requirement": "README/API/变更记录/1 篇 ADR"},
        {"id": "N13", "para_no": 81, "requirement": "文档即代码≥3 项（同仓库、同 PR、CI 检查）"},
        {"id": "N14", "para_no": 84, "requirement": "AI 文档抽查≥10 处并统计错误类型与比例"},
        {"id": "N15", "para_no": 90, "requirement": "PR 有效改动≥100 行、≥3 文件，含≥1 处应被拦截问题"},
        {"id": "N16", "para_no": 96, "requirement": "重合度=双方均发现/合并后总数，说明统计口径"},
        {"id": "N17", "para_no": 30, "requirement": "每任务≥1 次独立提交，提交信息“类型(范围): 简述”"},
        {"id": "N18", "para_no": 33, "requirement": "2 人小组需填分工表；分析与反思不得雷同"},
    ]

    data_gaps = {
        "policy": "报告数字只能来自 evidence/、git 记录或命令输出；下列数据在对应任务完成前不得填写",
        "wait_m3_t14": [
            {"item": "一键全流程首次/增量耗时与产物路径", "where": "表8 第5行", "evidence": "evidence/build/build-targets.md、logs/build-all-*.log"},
            {"item": "clean/compile/test/package 增量耗时", "where": "表8 R1-R4", "evidence": "同一环境连续两次执行的日志"},
            {"item": "两次构建产物校验值/文件大小", "where": "§7.5、表8 说明", "evidence": "evidence/build/repro-*.md"},
            {"item": "四任务最终提交号", "where": "表18 第4列", "evidence": "git log --oneline、evidence/acceptance/report-data.json"},
            {"item": "CI 与部署最终结论", "where": "表2 CI 行、表13 CI 检查", "evidence": ".github/workflows/*、运行记录"},
        ],
        "wait_q4_t15": [
            {"item": "覆盖率终值、复杂度 A→B", "where": "表18 R1C2", "evidence": "evidence/test/coverage.json"},
            {"item": "依赖数、漏洞数终值", "where": "表18 R2C2", "evidence": "evidence/deps/*.json"},
            {"item": "文档份数、AI 校验错误率", "where": "表18 R3C2", "evidence": "evidence/docs/final-check.md"},
            {"item": "审查意见条数、重合度", "where": "表18 R4C2、表17 末行", "evidence": "evidence/review/three-way-comparison.md"},
            {"item": "E1-E6 存放位置", "where": "表20 第4列", "evidence": "evidence/acceptance/checklist.md"},
            {"item": "AI 生成占比（5 环节）", "where": "表22 第4列", "evidence": "各成员记录 + report-data.json"},
            {"item": "§8 总结三点所需终值", "where": "P143-P150", "evidence": "同上"},
            {"item": "§7 全部引用数字", "where": "P112-P139", "evidence": "同上"},
        ],
        "wait_other_tasks": [
            {"tables": ["表4"], "task": "t2", "owner": "backend", "evidence": "evidence/ai/"},
            {"tables": ["表5"], "task": "t5", "owner": "qa", "evidence": "evidence/analysis/"},
            {"tables": ["表6", "表7"], "task": "t7/t8/t9", "owner": "backend+qa", "evidence": "evidence/debug/、evidence/test/"},
            {"tables": ["表9", "表10", "表11"], "task": "t4", "owner": "build", "evidence": "evidence/build/、evidence/deps/"},
            {"tables": ["表12", "表13", "表14"], "task": "t12/t13", "owner": "docs", "evidence": "evidence/docs/"},
            {"tables": ["表15", "表16", "表17"], "task": "t10/t11", "owner": "qa+backend", "evidence": "evidence/review/"},
            {"tables": ["表2"], "task": "t4（CI/静态分析）+ t12（文档工具）", "owner": "build+docs", "evidence": "workflow、工具版本输出"},
        ],
        "human_input": [
            {"item": "姓名、学号、班级、指导教师", "where": "封面 T1.R0/R1/R3/R4"},
            {"item": "实验学期、实验日期", "where": "封面 T1.R5/R6"},
            {"item": "小组成员姓名/学号/分工/工作量占比", "where": "表19"},
            {"item": "成绩", "where": "封面 T1.R7（教师填写）"},
        ],
        "template_gaps": [
            {"id": "A1", "item": "题注缺“表21”", "action": "保持原编号“表22”并在正文说明"},
            {"id": "A2", "item": "五（三）2 无答题段", "action": "在 P079 后插入 1 个 Normal 段落"},
            {"id": "A4", "item": "空单元格无“(空)”占位", "action": "直接写入 run；校验以空段落为准"},
        ],
    }

    sha = hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()
    origin_path = Path(r"D:\study\高级软工\第五章 综合实验报告.docx")
    origin_sha = hashlib.sha256(origin_path.read_bytes()).hexdigest()
    tz = timezone(timedelta(hours=8))
    data = {
        "schema_version": "1.0",
        "generated_at": datetime.now(tz).isoformat(timespec="seconds"),
        "generator": "report/tools/generate_template.py",
        "source": {
            "origin": str(origin_path),
            "copy": str(TEMPLATE),
            "sha256": sha,
            "origin_sha256": origin_sha,
            "bytes": TEMPLATE.stat().st_size,
            "sha256_origin_same": sha == origin_sha,
        },
        "counts": {
            "paragraphs": len(paragraphs),
            "tables": len(tables),
            "headings": len(headings),
            "answer_slots": len(answer_slots),
            "fill_cells": sum(t["fill_cell_count"] for t in tables),
            "inline_shapes": len(doc.inline_shapes),
        },
        "page_setup": {
            "page": "A4 21.0×29.7cm",
            "margins_cm": {"left": 2.5, "right": 2.5, "top": 2.5, "bottom": 2.5},
            "footer": "页码（字段 1）",
            "normal_font": {"latin": "Times New Roman", "east_asia": "宋体", "size_pt": 12.0},
            "table_font_pt": 10.5,
            "table_style": "Table Grid",
        },
        "cover": {
            "table_id": "T1",
            "label": "封面信息表（模板未编号）",
            "fields": [
                {"row": 0, "label": "姓　　名", "prefilled": None},
                {"row": 1, "label": "学　　号", "prefilled": None},
                {"row": 2, "label": "专　　业", "prefilled": "计算机应用技术"},
                {"row": 3, "label": "班　　级", "prefilled": None},
                {"row": 4, "label": "指导教师", "prefilled": None},
                {"row": 5, "label": "实验学期", "prefilled": "20   —20    学年第    学期"},
                {"row": 6, "label": "实验日期", "prefilled": "年    月    日"},
                {"row": 7, "label": "成　　绩", "prefilled": None, "note": "由教师填写，学生留空"},
            ],
            "report_title": "《高级软件工程》课程实验报告",
            "chapter_title": "第五章  如何高效地进行软件开发",
            "subtitle": "智能化开发全流程综合实验",
        },
        "outline": headings,
        "tables": tables,
        "answer_slots": answer_slots,
        "word_count_rules": word_rules,
        "numeric_requirements": numeric_requirements,
        "data_gaps": data_gaps,
        "template_anomalies": [
            {"id": "A1", "desc": "题注编号缺“表21”：正文从表20 直接跳到表22（AI 使用声明）", "impact": "引用时按模板原编号写“表22”，并在 t16 说明模板缺号；不得自行改号"},
            {"id": "A2", "desc": "五（三）2 的 300 字论证没有预留答题段落（P079 后即 P080 小标题）", "impact": "t16 需插入正文段落，保持 Normal 样式与宋体/Times New Roman 12pt"},
            {"id": "A3", "desc": "封面与表1 有多处行内空白（学期、日期、CPU/内存、Git 版本）", "impact": "只能保留模板文字后补数字，不得整格替换导致模板文字丢失"},
            {"id": "A4", "desc": "待填单元格是真正的空段落，没有“(空)”占位文字", "impact": "填写时直接写入 run；检索“(空)”查不到残留，校验应以空段落/空白段为准"},
        ],
        "fill_rules": [
            "所有数字必须能在 evidence/ 或 git 记录中复核；无实测数据时留空并在 t16 向队长报缺口，禁止估值",
            "空单元格（kind=empty）整格写入；行内空白（kind=inline）保留模板文字只填空格",
            "二选一/三选一（kind=choice）删除未选项，只保留实际结论",
            "表格文字沿用 10.5pt Times New Roman + 宋体，居中列保持居中",
            "不得改动模板题注、章节标题与表格结构；不得删改模板要求文字",
        ],
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


if __name__ == "__main__":
    data = build()
    print("tables:", data["counts"]["tables"])
    print("fill_cells:", data["counts"]["fill_cells"])
    print("answer_slots:", data["counts"]["answer_slots"])
    for t in data["tables"]:
        print(f"{t['id']:>4} {t['label']:<6} rows={t['rows']:<2} cols={t['cols']} fill={t['fill_cell_count']:<3} {t['purpose'][:28]}")
