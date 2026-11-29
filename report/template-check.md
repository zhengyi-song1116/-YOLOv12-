# 模板解析一致性校验

- 时间：2026-11-29T17:08:10+08:00
- 命令：`python -X utf8 report/tools/verify_template.py`
- 模板：`D:\dsstudy\yolopest\report\template\第五章 综合实验报告.docx`
- SHA256：`7455c80142894445bfbb77a3986d73c098893b799f4caffe03e6abb7d9146516`
- 结论：**PASS**（21/21 项通过）

| 检查项 | 结果 | 细节 |
|---|---|---|
| 模板副本 SHA256 == 原件 SHA256 | PASS | 7455c80142894445bfbb77a3986d73c098893b799f4caffe03e6abb7d9146516 / 7455c80142894445bfbb77a3986d73c098893b799f4caffe03e6abb7d9146516 |
| template.json 记录的 sha256 与实测一致 | PASS | 7455c80142894445bfbb77a3986d73c098893b799f4caffe03e6abb7d9146516 |
| docx 表格数 = 22 | PASS | 实测 22 |
| template.json 表格数 = 22 | PASS | 记录 22 |
| 段落数 / 标题数 / 答题空行 与记录一致 | PASS | {'paragraphs': 163, 'tables': 22, 'headings': 34, 'answer_slots': 28, 'fill_cells': 290, 'inline_shapes': 0} |
| 全部 22 表维度一致 | PASS |  |
| 表编号序列（含缺号表21） | PASS | 封面信息表,表1,表2,表3,表4,表5,表6,表7,表8,表9,表10,表11,表12,表13,表14,表15,表16,表17,表18,表19,表20,表22 |
| 待填单元格均为空或含空白占位 | PASS |  |
| 待填单元格总数 = 290 | PASS | 实测 290 |
| §7 五题各 4 个空行 | PASS | {'1': 4, '2': 4, '3': 4, '4': 4, '5': 4, 'S8': 8} |
| §8 8 个空行 | PASS | [143, 144, 145, 146, 147, 148, 149, 150] |
| §7 每题 ≥150 字 | PASS |  |
| §8 300–500 字 | PASS |  |
| 五（三）2 ≤300 字且无预留空行 | PASS |  |
| 表4 提示词 ≤50 字 | PASS |  |
| PLAN.md 含 待填单元格 290 | PASS |  |
| PLAN.md 含 答题空行 28 | PASS |  |
| PLAN.md 含 表格 22 | PASS |  |
| PLAN.md 含 模板 SHA256 | PASS |  |
| PLAN.md 含 M3 缺口章节 | PASS |  |
| PLAN.md 含 Q4 缺口章节 | PASS |  |
