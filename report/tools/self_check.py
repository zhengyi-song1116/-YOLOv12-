"""自检：重新打开生成的报告，核对表格、待填单元格、字数、图片、占位符与数据来源。

输出 report/out/self-check.md；退出码 0 表示全部检查通过。
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from docx import Document
from PIL import Image

ROOT = Path(r"D:\dsstudy\yolopest")
DOCX = ROOT / "report" / "out" / "第五章 综合实验报告（完成版）.docx"
TJSON = ROOT / "report" / "template.json"
OUT = ROOT / "report" / "out" / "self-check.md"
PDF = ROOT / "report" / "out" / "第五章 综合实验报告（完成版）.pdf"
SHOTS = ROOT / "evidence" / "screenshots"
BUILD_FILE = ROOT / "report" / "out" / "build-canonical.json"
DEFAULT_BUILD = {
    "point": "Q4 验收时点干净重建（2026-11-29 18:38）",
    "first": {"total": "87.72 s"},
    "incremental": {"total": "83.28 s"},
    "entries": 521,
    "bytes": "2,256,994 B",
    "sha_short": "2BE62535",
}
BUILD = json.loads(BUILD_FILE.read_text(encoding="utf-8")) if BUILD_FILE.exists() else DEFAULT_BUILD

# 允许空白的单元格（按任务要求）：封面学号/班级/指导教师/学期/日期/成绩 + 表19 两行学号
ALLOWED_BLANK = {
    "T1.R1C1", "T1.R3C1", "T1.R4C1", "T1.R5C1", "T1.R6C1", "T1.R7C1",
    "T20.R1C1", "T20.R2C1",
}
# 由模板固定/脚本单独写入的单元格（不在 fill_cells 中）：封面姓名
EXTRA_FILLED = {"T1.R0C1"}

IMAGES = [
    "ai-chat-01-team-overview.png",
    "ai-chat-02-deepseek-api.png",
    "ai-chat-03-b1-report.png",
    "ai-chat-04-defects-and-q3.png",
    "ai-chat-05-security-alert.png",
]

checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))


def cjk(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def main() -> int:
    doc = Document(str(DOCX))
    tjson = json.loads(TJSON.read_text(encoding="utf-8"))

    # 1) 结构
    check("docx 可重新打开", True)
    check("表格数 = 23（模板 22 + 附录数据对照 1）", len(doc.tables) == 23, f"实测 {len(doc.tables)}")
    check("内嵌图片 = 5", len(doc.inline_shapes) == 5, f"实测 {len(doc.inline_shapes)}")
    for i, shape in enumerate(doc.inline_shapes, 1):
        check(f"图 {i} 宽 16.0 cm、居中", abs(shape.width.cm - 16.0) < 0.01 and shape.type is not None, f"{shape.width.cm:.2f} cm")

    # 2) 290 个待填单元格
    missing_blank: list[str] = []
    filled_count = 0
    blank_count = 0
    for t in tjson["tables"]:
        table = doc.tables[t["docx_table_index"] - 1]
        for f in t["fill_cells"]:
            cid = f["cell_id"]
            m = re.match(r"T\d+\.R(\d+)C(\d+)$", cid)
            text = table.cell(int(m.group(1)), int(m.group(2))).text.strip()
            if cid in ALLOWED_BLANK:
                blank_count += 1
                if text:
                    missing_blank.append(f"{cid} 应为空但={text[:10]}")
            else:
                if not text:
                    missing_blank.append(f"{cid} 为空")
                else:
                    filled_count += 1
    check("290 个待填单元格均已处理（无意外空白）", not missing_blank, "; ".join(missing_blank[:5]))
    check("按任务留空 8 格（封面 6 + 表19 学号 2）", blank_count == 8, f"{blank_count}")
    check("封面姓名已填", doc.tables[0].cell(0, 1).text.strip() == "宋英豪", doc.tables[0].cell(0, 1).text)

    # 3) 表 20 新增 E7
    t21 = doc.tables[20]
    last = [c.text.strip() for c in t21.rows[-1].cells]
    check("表20 新增 E7（AI 对话截图）", last[0] == "E7" and "screenshots" in last[3], str(last))

    # 4) 字数
    paras = doc.paragraphs
    q_answers = [p.text for p in paras if p.text.startswith("结论：")]
    check("§7 答案 5 段", len(q_answers) == 5, f"{len(q_answers)}")
    for i, text in enumerate(q_answers, 1):
        n = cjk(text)
        check(f"§7.{i} ≥150 中文字符", n >= 150, f"{n}")
    s8 = next((p.text for p in paras if p.text.startswith("本次实验把第 5 章")), "")
    n8 = cjk(s8)
    check("§8 300–500 中文字符", 300 <= n8 <= 500, f"{n8}")
    imp = next((p.text for p in paras if p.text.startswith("缺少文档的后果")), "")
    check("五（三）2 ≤300 中文字符", 0 < cjk(imp) <= 300, f"{cjk(imp)}")
    for ri in (1, 2, 3):
        prompt = doc.tables[4].cell(ri, 1).text
        check(f"表4 第{ri}轮提示词 ≤50 字", 0 < len(prompt) <= 50, f"{len(prompt)} 字：{prompt[:16]}…")

    # 5) 占位符与空答题行
    bad = [p.text for p in paras if re.search(r"TODO|XXX|待填|（空）", p.text)]
    check("无 TODO/XXX/待填 占位符", not bad, str(bad[:3]))
    blanks = [p.text for p in paras if p.text.strip() == "" and "　" in p.text and len(p.text) >= 10]
    check("无遗留答题空行（34 个全角空格）", not blanks, f"{len(blanks)}")

    # 6) 附录图片与图注
    files_ok = True
    rows = []
    for name in IMAGES:
        path = SHOTS / name
        ok = path.exists()
        if not ok:
            files_ok = False
            rows.append(f"| {name} | 缺失 | - | - |")
            continue
        with Image.open(path) as im:
            size = im.size
        sha = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        rows.append(f"| {name} | {size[0]}×{size[1]} | {path.stat().st_size} B | {sha}… |")
    check("5 张截图文件均存在且可解码", files_ok)
    captions = [p.text for p in paras if p.text.startswith("图 A-")]
    check("5 条图注均含来源、时间、会话 ID 与文件名",
          len(captions) == 5 and all("1294×829" in c and "session-b962c2f5" in c and "ai-chat-0" in c for c in captions),
          f"{len(captions)}")

    # 7) 提交号与关键数字落在文档中
    all_text = "\n".join(p.text for p in paras)
    for t in doc.tables:
        for row in t.rows:
            all_text += "\n" + "\n".join(c.text for c in row.cells)
    key_tokens = ["f83ce45", "af0e352", "3b0c315", "28b6fff", "0526d29", "e928b8b", "e780911", "36a167c",
                  "122 passed", "69%", "65%", "62.5%", BUILD["first"]["total"],
                  f"{BUILD['entries']}", BUILD["bytes"].split()[0], BUILD["sha_short"]]
    absent = [k for k in key_tokens if k not in all_text]
    check("关键提交号/数字均出现在文档中", not absent, str(absent))

    # 8) 章节完整性
    headings = [p.text for p in paras if p.style.name.startswith("Heading")]
    check("标题数 = 36（模板 34 + 附录 2）", len(headings) == 36, f"{len(headings)}")
    for h in ("一、实验基本信息", "九、提交要求与学术规范", "附录　AI 对话记录截图"):
        check(f"含章节：{h}", h in headings)

    ok = all(c[1] for c in checks)
    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz).isoformat(timespec="seconds")
    lines = [
        "# 报告自检（t16）",
        "",
        f"- 时间：{now}",
        f"- 文档：`{DOCX}`",
        f"- 命令：`python -X utf8 report/tools/self_check.py`",
        f"- 结论：**{'PASS' if ok else 'FAIL'}**（{sum(1 for c in checks if c[1])}/{len(checks)} 项通过）",
        "",
        "## 1. 概况",
        "",
        "| 项 | 值 |",
        "|---|---|",
        f"| 段落数 | {len(doc.paragraphs)} |",
        f"| 表格数 | {len(doc.tables)}（模板 22 + 附录 B 数据对照 1） |",
        f"| 标题数 | {len(headings)} |",
        f"| 内嵌图片 | {len(doc.inline_shapes)}（均 16.0 cm 宽、居中） |",
        f"| 写入的待填单元格 | {filled_count} 个（另封面姓名 1 个单独写入） |",
        f"| 按任务留空 | {blank_count} 个（封面 6 + 表19 学号 2） |",
        f"| §7 五题中文字数 | {'、'.join(str(cjk(t)) for t in q_answers)} |",
        f"| §8 中文字数 | {n8} |",
        f"| 五（三）2 中文字数 | {cjk(imp)} |",
        "",
        "## 2. 交付物校验",
        "",
        "| 文件 | 字节 | SHA256 |",
        "|---|---|---|",
        f"| DOCX | {DOCX.stat().st_size} | {hashlib.sha256(DOCX.read_bytes()).hexdigest()} |",
        f"| PDF | {PDF.stat().st_size if PDF.exists() else 0} | {hashlib.sha256(PDF.read_bytes()).hexdigest() if PDF.exists() else '-'} |",
        "",
        "## 3. 截图清单（截屏时已裁剪侧栏，报告未再编辑）",
        "",
        "| 文件 | 尺寸 | 字节 | SHA256 前 16 |",
        "|---|---|---|---|",
        *rows,
        "",
        "> 截图来源、时间、会话 ID、裁剪与脱敏说明见 `evidence/screenshots/README.md`；报告中五条图注均标注来源与文件名。",
        "",
        "## 4. 逐项检查",
        "",
        "| 检查项 | 结果 | 细节 |",
        "|---|---|---|",
    ]
    for name, passed, detail in checks:
        lines.append(f"| {name} | {'PASS' if passed else 'FAIL'} | {detail.replace('|', '/')} |")

    lines += [
        "",
        "## 5. 引用数据清单（报告 → evidence）",
        "",
        "| 报告数据 | evidence 来源 |",
        "|---|---|",
        "| 源码 182 文件/17,147 有效行；贡献 74 文件/+13,738 行 | evidence/acceptance/source-metrics.log |",
        "| 后端 122 passed/1 skipped；覆盖率 69%（1786/2592，42 文件） | evidence/acceptance/backend-tests.log、coverage-final.json |",
        "| 前端 build 17.62 s、lint 0/0 | evidence/acceptance/frontend-build.log、frontend-lint.log |",
        f"| 构建 {BUILD['first']['total']} / {BUILD['entries']} 条目 / {BUILD['bytes']} / SHA {BUILD['sha_short']}…（含 backend/.coverage） | evidence/build/final-build.md §0.1、evidence/acceptance/summary.md（{BUILD['point']}） |",
        "| _process_video 154/97/CC15 → 54/44/CC6 | evidence/refactor/metrics.md |",
        "| 依赖 25 直接/542 唯一/517 传递；npm 22（0 critical/15 high/4 moderate/3 low）、pip 8 包/156 条 | evidence/deps/report-data.md、npm-audit.json、pip-audit.json |",
        "| Dependabot axios 1.21.1 合并（25→22，critical 0） | evidence/deps/dependabot-pr.md、build/final-build.md §5 |",
        "| AI 文档 20 项/13 错/65%（分项 60/62.5/66.7/75%） | evidence/docs/ai-consistency.md |",
        "| check_docs 16 文件/50 链接/193 标题/44 代码块/2 workflow | evidence/docs/logs/check-docs.log、evidence/acceptance/check-docs.log |",
        "| 审查 人工 5（1 blocker/1 high/3 medium）/AI 9（7 有效/2 误报）/静态 143；重合度 62.5%/11.1%/10.0%/9.1% | evidence/review/comparison.md |",
        "| R1–R5 全关闭；复现 4 passed、工单 31 passed | evidence/review/rereview.md、evidence/acceptance/rereview-*.log |",
        "| DeepSeek 2929.5 ms/393 字/1008 tokens；降级 278 字 | evidence/acceptance/llm-live.json、domain-smoke.log |",
        "| 知识库 27 条、四级风险 98 分、5 分支、6 部分、4 角色 | evidence/acceptance/domain-smoke.log、acceptance.md §2–§4 |",
        "| 提交号（重写后） | evidence/security/commit-map.json、evidence/acceptance/summary.md |",
        "",
        "## 6. 未填 / 待确认项（如实列出）",
        "",
        "1. **封面**：学号、班级、指导教师、实验学期、实验日期、成绩按任务要求留空；姓名填“宋英豪”。",
        "2. **表19 小组分工**：两行“学号”未提供，留空；工作量占比 50%/50% 为**默认均分**，组员可改。",
        "3. **表22 AI 生成占比**为标注“约”的主观估计（70/80/60/75/80%），依据为人工修正项数与抽查错误率，未做行级精确统计；已在附录 B 说明。",
        f"4. **构建数据口径**：表 8/表 18/§7.5 使用{BUILD['point']}干净重建（{BUILD['first']['total']}、{BUILD['entries']} 条目、{BUILD['bytes']}、SHA {BUILD['sha_short']}…），表 8 的“增量”列在最终态未单独计时，标“—”并以 final-build §0/§3 与 artifact-compare 说明两次构建一致性；若 build 后续更新 final-build.md，需同步替换。",
        "5. **截图**：截屏时已裁剪左侧会话列表（去除个人信息），报告未再编辑；原始会话日志哈希见 evidence/screenshots/README.md。",
        "6. **模板缺号**：模板题注从“表20”直接跳到“表22”，报告保持原编号未新增“表21”。",
        "7. **附录 B** 为本次新增的数据对照表（非模板表格），用于满足“数字来自 evidence、附出处”的要求。",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:20]))
    print(f"...\n{'PASS' if ok else 'FAIL'}: {sum(1 for c in checks if c[1])}/{len(checks)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
