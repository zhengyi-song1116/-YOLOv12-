"""校验 report/template.json 与模板 docx 的一致性，并核对 PLAN.md 的关键数字。

用法：python -X utf8 report/tools/verify_template.py
输出：report/template-check.md（含命令、时间、逐项结论）；不修改模板。
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from docx import Document

ROOT = Path(r"D:\dsstudy\yolopest")
TEMPLATE = ROOT / "report" / "template" / "第五章 综合实验报告.docx"
ORIGIN = Path(r"D:\study\高级软工\第五章 综合实验报告.docx")
TJSON = ROOT / "report" / "template.json"
PLAN = ROOT / "report" / "PLAN.md"
OUT = ROOT / "report" / "template-check.md"

checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))


def main() -> int:
    data = json.loads(TJSON.read_text(encoding="utf-8"))
    doc = Document(str(TEMPLATE))

    # 1. 哈希一致：模板副本未被改动
    h_copy = hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()
    h_origin = hashlib.sha256(ORIGIN.read_bytes()).hexdigest()
    check("模板副本 SHA256 == 原件 SHA256", h_copy == h_origin, f"{h_copy} / {h_origin}")
    check("template.json 记录的 sha256 与实测一致", data["source"]["sha256"] == h_copy, data["source"]["sha256"])

    # 2. 结构计数
    check("docx 表格数 = 22", len(doc.tables) == 22, f"实测 {len(doc.tables)}")
    check("template.json 表格数 = 22", len(data["tables"]) == 22, f"记录 {len(data['tables'])}")
    check("段落数 / 标题数 / 答题空行 与记录一致",
          data["counts"]["paragraphs"] == 163 and data["counts"]["headings"] == 34 and data["counts"]["answer_slots"] == 28,
          f"{data['counts']}")

    # 3. 表格维度与题注顺序
    dims_ok = True
    for i, t in enumerate(doc.tables, start=1):
        rec = data["tables"][i - 1]
        if rec["rows"] != len(t.rows) or rec["cols"] != len(t.columns):
            dims_ok = False
            check(f"T{i} 维度一致", False, f"docx {len(t.rows)}x{len(t.columns)} vs json {rec['rows']}x{rec['cols']}")
    check("全部 22 表维度一致", dims_ok)

    labels = [t["label"] for t in data["tables"]]
    expected = ["封面信息表"] + [f"表{i}" for i in range(1, 21)] + ["表22"]
    check("表编号序列（含缺号表21）", labels == expected, ",".join(labels))

    # 4. 待填单元格必须确实是空/含空白，且不落在表头
    bad_fill = []
    total_fill = 0
    for t in data["tables"]:
        for row in t["cells"]:
            for cell in row:
                if not cell["fill_required"]:
                    continue
                total_fill += 1
                if cell["r"] == 0:
                    bad_fill.append((t["id"], cell["cell_id"], "表头被标记待填"))
                if cell["text"].strip() and not re.search(r"(　|\s{2,}|：\s*$|→|%|／)", cell["text"]):
                    bad_fill.append((t["id"], cell["cell_id"], f"非空白文本 {cell['text']!r}"))
    check("待填单元格均为空或含空白占位", not bad_fill, "; ".join(str(b) for b in bad_fill[:5]))
    check("待填单元格总数 = 290", total_fill == 290, f"实测 {total_fill}")

    # 5. 答题空行与文案要求
    slots = data["answer_slots"]
    groups = {}
    for s in slots:
        groups.setdefault(s["group"], []).append(s["para_no"])
    check("§7 五题各 4 个空行", all(len(groups.get(q, [])) == 4 for q in ["1", "2", "3", "4", "5"]), str({k: len(v) for k, v in groups.items()}))
    check("§8 8 个空行", len(groups.get("S8", [])) == 8, str(groups.get("S8")))
    rules = {r["id"]: r for r in data["word_count_rules"]}
    check("§7 每题 ≥150 字", rules["S7"]["min_chars"] == 150)
    check("§8 300–500 字", rules["S8"]["min_chars"] == 300 and rules["S8"]["max_chars"] == 500)
    check("五（三）2 ≤300 字且无预留空行", rules["S5-3-2"]["max_chars"] == 300 and rules["S5-3-2"]["missing_slot"] is True)
    check("表4 提示词 ≤50 字", rules["T5-1"]["max_chars"] == 50)

    # 6. PLAN.md 关键数字一致
    plan = PLAN.read_text(encoding="utf-8")
    for token, label in [
        ("290", "待填单元格 290"),
        ("28", "答题空行 28"),
        ("22（含封面信息表", "表格 22"),
        ("7455C80142894445BFBB77A3986D73C098893B799F4CAFFE03E6ABB7D9146516", "模板 SHA256"),
        ("必须等 M3", "M3 缺口章节"),
        ("必须等 Q4", "Q4 缺口章节"),
    ]:
        check(f"PLAN.md 含 {label}", token in plan)

    # 7. 输出
    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz).isoformat(timespec="seconds")
    ok = all(c[1] for c in checks)
    lines = [
        "# 模板解析一致性校验",
        "",
        f"- 时间：{now}",
        "- 命令：`python -X utf8 report/tools/verify_template.py`",
        f"- 模板：`{TEMPLATE}`",
        f"- SHA256：`{h_copy}`",
        f"- 结论：**{'PASS' if ok else 'FAIL'}**（{sum(1 for c in checks if c[1])}/{len(checks)} 项通过）",
        "",
        "| 检查项 | 结果 | 细节 |",
        "|---|---|---|",
    ]
    for name, passed, detail in checks:
        lines.append(f"| {name} | {'PASS' if passed else 'FAIL'} | {detail.replace('|', '/')} |")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
