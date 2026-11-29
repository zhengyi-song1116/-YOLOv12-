"""从 report/template.json 生成 report/fill-cells.md：逐表列出全部待填单元格，供 t16 使用。"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\dsstudy\yolopest")
TJSON = ROOT / "report" / "template.json"
OUT = ROOT / "report" / "fill-cells.md"

KIND_ZH = {
    "empty": "整格空白",
    "inline": "行内空白",
    "choice": "选项择一",
    "percent": "百分比",
}


def main() -> None:
    data = json.loads(TJSON.read_text(encoding="utf-8"))
    lines = [
        "# 待填单元格总表（290 格）",
        "",
        f"> 来源：`report/template.json`（由 `report/tools/generate_template.py` 解析 `report/template/第五章 综合实验报告.docx` 生成）；"
        f"模板 SHA256 `{data['source']['sha256']}`。",
        "> `empty`=整格空白直接写入；`inline`=保留模板文字只填空格；`choice`=按“／”择一；`percent`=只填数字。",
        "",
    ]
    total = 0
    for t in data["tables"]:
        lines.append(f"## {t['label']}（{t['id']}，{t['rows']}×{t['cols']}，{t['fill_cell_count']} 格）")
        lines.append("")
        lines.append(f"- 题注：{t['caption'] or '（封面无题注）'}")
        lines.append(f"- 负责：{t['owner']} / {t['task']}")
        lines.append(f"- 数据来源：{'；'.join(t['sources'])}")
        lines.append(f"- 缺口：{t['gap']}")
        lines.append(f"- 填写说明：{t['fill_note']}")
        if not t["fill_cells"]:
            lines.append("")
            lines.append("无待填单元格（模板固定内容，保持原样）。")
            lines.append("")
            continue
        lines.append("")
        lines.append("| 单元格 | 方式 | 模板现有文字 | 填写提示 |")
        lines.append("|---|---|---|---|")
        for f in t["fill_cells"]:
            total += 1
            current = f["current"].replace("　", "␣").replace("|", "/") or "（空白）"
            hint = f["hint"].replace("|", "/") or "—"
            lines.append(
                f"| `{f['cell_id']}` | {KIND_ZH.get(f['kind'], f['kind'])} | {current} | {hint} |"
            )
        lines.append("")
    lines.append(f"合计：**{total}** 个待填单元格（与 template.json `counts.fill_cells` 一致）。")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"fill cells written: {total} -> {OUT}")


if __name__ == "__main__":
    main()
