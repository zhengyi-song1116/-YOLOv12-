"""原样导出《第五章 综合实验报告》模板结构，供后续填写使用（只读模板，不修改）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


def iter_block_items(parent):
    from docx.document import Document as _Document
    from docx.oxml.ns import qn

    if isinstance(parent, _Document):
        parent_elm = parent.element.body
    else:
        parent_elm = parent._tc
    for child in parent_elm.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


def cell_signature(cell) -> str:
    """返回单元格文本并按合并情况标注跨度，便于识别合并单元格。"""
    text = "\n".join(p.text.strip() for p in cell.paragraphs if p.text.strip())
    tcPr = cell._tc.tcPr
    spans = []
    if tcPr is not None:
        grid = tcPr.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}gridSpan"
        )
        if grid is not None:
            spans.append("span=" + grid.get(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val", "?"
            ))
        vm = tcPr.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}vMerge"
        )
        if vm is not None:
            val = vm.get(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
            )
            spans.append("vMerge=" + (val or "continue"))
    suffix = f" <{' '.join(spans)}>" if spans else ""
    return (text if text else "(空)") + suffix


def main(src: str, out_json: str, out_txt: str) -> None:
    doc = Document(src)
    blocks = list(iter_block_items(doc))
    lines = []
    structure = {"source": src, "blocks": [], "paragraphs": [], "tables": []}
    para_no = 0
    table_no = 0
    for idx, block in enumerate(blocks):
        if isinstance(block, Paragraph):
            para_no += 1
            text = block.text
            style = block.style.name if block.style is not None else ""
            num_pr = block._p.pPr.numPr if block._p.pPr is not None else None
            numbering = ""
            if num_pr is not None:
                ilvl = num_pr.ilvl.val if num_pr.ilvl is not None else 0
                num_id = num_pr.numId.val if num_pr.numId is not None else ""
                numbering = f"numId={num_id} ilvl={ilvl}"
            structure["paragraphs"].append(
                {
                    "index": idx,
                    "para_no": para_no,
                    "style": style,
                    "numbering": numbering,
                    "text": text,
                    "runs": [r.text for r in block.runs],
                    "bold": [bool(r.bold) for r in block.runs],
                }
            )
            structure["blocks"].append({"type": "p", "index": idx, "para_no": para_no})
            lines.append(f"[P{para_no:03d}] style={style!r} num={numbering!r} :: {text}")
        else:
            table_no += 1
            rows = []
            for ri, row in enumerate(block.rows):
                cells = [cell_signature(c) for c in row.cells]
                rows.append(cells)
            structure["tables"].append(
                {
                    "table_no": table_no,
                    "index": idx,
                    "rows": len(block.rows),
                    "cols": len(block.columns),
                    "style": block.style.name if block.style is not None else "",
                    "data": rows,
                }
            )
            structure["blocks"].append({"type": "tbl", "index": idx, "table_no": table_no})
            lines.append(f"[TABLE {table_no}] rows={len(block.rows)} cols={len(block.columns)}")
            for ri, cells in enumerate(rows):
                lines.append(f"  R{ri:02d} | " + " | ".join(cells))

    sec_info = []
    for si, section in enumerate(doc.sections):
        sec_info.append(
            {
                "index": si,
                "page_width_cm": round(section.page_width.cm, 2),
                "page_height_cm": round(section.page_height.cm, 2),
                "left_margin_cm": round(section.left_margin.cm, 2),
                "right_margin_cm": round(section.right_margin.cm, 2),
                "top_margin_cm": round(section.top_margin.cm, 2),
                "bottom_margin_cm": round(section.bottom_margin.cm, 2),
                "header": [p.text for p in section.header.paragraphs if p.text.strip()],
                "footer": [p.text for p in section.footer.paragraphs if p.text.strip()],
            }
        )
    structure["sections"] = sec_info
    structure["counts"] = {
        "paragraphs": para_no,
        "tables": table_no,
        "inline_shapes": len(doc.inline_shapes),
    }
    Path(out_json).write_text(
        json.dumps(structure, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    Path(out_txt).write_text("\n".join(lines), encoding="utf-8")
    print(f"paragraphs={para_no} tables={table_no} sections={len(sec_info)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
