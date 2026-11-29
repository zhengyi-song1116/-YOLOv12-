#!/usr/bin/env python3
"""文档即代码检查脚本（docs-as-code）。

检查项：
1. 编码：所有受检文档必须是合法 UTF-8，且不含 NUL 字节（BOM 给出警告）。
2. 代码块：围栏必须成对闭合、有语言标注；语言在允许列表内；``json`` 代码块必须能被 ``json.loads`` 解析。
3. 必需章节：对 README、CHANGELOG、docs/* 等规定文件校验必需标题（子串匹配）。
4. 内部链接：Markdown 相对链接（含锚点/URL 编码）必须指向存在的文件或目录；忽略 http(s)/mailto/页内锚点。
5. YAML：``.github/workflows/*.yml`` 必须是 UTF-8、缩进不含 Tab；优先用 PyYAML 解析（不可用时做结构行检查），
   并校验 ``name``、``on``、``jobs`` 与每个 job 的 ``runs-on``/``uses``。
6. 占位符：受检文档不得残留 TODO/TBD/FIXME/XXX。
7. 文档流程：``.github/workflows/docs.yml`` 存在且调用 ``scripts/check_docs.py``。
8. 字数：``docs/IMPORTANCE.md`` 的首段论证（中文字符，不含标点/空格）不得超过 300 字。

用法：
    python scripts/check_docs.py            # 人类可读输出，失败退出 1
    python scripts/check_docs.py --verbose  # 打印每个文件的检查摘要
    python scripts/check_docs.py --json     # 机器可读结果

退出码：0 = 全部通过；1 = 存在错误；2 = 脚本自身参数/环境问题。
本脚本仅依赖 Python 3.11 标准库（PyYAML 为可选增强）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

# ---------------------------------------------------------------- 配置

# 必需章节：文件相对路径 -> 标题必须包含的子串列表
REQUIRED_HEADINGS: dict[str, list[str]] = {
    "README.md": ["项目简介", "三大创新点", "环境要求", "快速开始", "配置说明", "常见问题"],
    "CHANGELOG.md": ["[1.0.0]", "Added", "Changed", "Fixed", "Security"],
    "docs/READERS.md": ["读者类型总览", "文档地图", "维护约定"],
    "docs/API.md": [
        "接口约定",
        "知识库接口",
        "风险预警接口",
        "处置工单接口",
        "错误码汇总",
        "源码对照表",
    ],
    "docs/ARCHITECTURE.md": ["分层架构", "模块划分", "检测 → 预警 → 工单闭环流程", "关键时序", "数据模型"],
    "docs/DEPLOYMENT.md": ["本地部署", "环境变量", "已知限制与风险"],
    "docs/ADR-001-知识库存储选型.md": ["背景", "决策", "被否方案", "后果", "迁移触发条件"],
    "docs/ADR-002-风险评分模型.md": ["背景", "决策", "被否方案", "后果"],
    "docs/IMPORTANCE.md": ["文档重要性论证"],
}

ALLOWED_FENCE_LANGS = {
    "bash",
    "powershell",
    "json",
    "text",
    "mermaid",
    "python",
    "yaml",
    "http",
    "ts",
    "tsx",
    "js",
    "sql",
}

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".conda", "dist", "_dump"}
SKIP_FILES = {"docs/DESIGN_CONTRACT.md"}  # 外部契约，只读，不参与自有文档规则
PLACEHOLDER_RE = re.compile(r"\b(TODO|TBD|FIXME|XXX)\b")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")

# ---------------------------------------------------------------- 工具


class Report:
    """收集错误/警告与统计。"""

    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.stats: dict[str, int] = {
            "files": 0,
            "links": 0,
            "headings": 0,
            "fences": 0,
            "workflows": 0,
        }

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def collect_files(root: Path) -> list[Path]:
    """收集受检 Markdown：根 README/CHANGELOG + docs/**.md + evidence/docs/*.md。"""
    files: list[Path] = []
    for name in ("README.md", "CHANGELOG.md"):
        path = root / name
        if path.is_file():
            files.append(path)
    for base in (root / "docs", root / "evidence" / "docs"):
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            if rel in SKIP_FILES:
                continue
            if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
                continue
            files.append(path)
    return files


def check_encoding(path: Path, root: Path, report: Report) -> tuple[str, list[str]] | None:
    """校验 UTF-8 编码并返回文本行。"""
    data = path.read_bytes()
    rel = path.relative_to(root).as_posix()
    if b"\x00" in data:
        report.error(f"{rel}: 文件包含 NUL 字节，不是文本文件")
        return None
    if data.startswith(b"\xef\xbb\xbf"):
        report.warn(f"{rel}: 含 UTF-8 BOM，建议保存为无 BOM")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        report.error(f"{rel}: 不是合法 UTF-8（{exc}）")
        return None
    return text, text.splitlines()


def check_fences(rel: str, lines: list[str], report: Report) -> None:
    """校验围栏闭合、语言标注与 JSON 可解析。"""
    in_fence = False
    lang = ""
    start = 0
    body: list[str] = []
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            if not in_fence:
                info = stripped[3:].strip()
                if not info:
                    report.error(f"{rel}:{number}: 代码块缺少语言标注（应为 ```json 等）")
                lang = info.split()[0].lower() if info else ""
                if lang and lang not in ALLOWED_FENCE_LANGS:
                    report.warn(f"{rel}:{number}: 代码块语言 `{lang}` 不在已知列表")
                in_fence = True
                start = number
                body = []
                report.stats["fences"] += 1
                continue
            # 关闭围栏
            in_fence = False
            if lang == "json":
                payload = "\n".join(body).strip()
                if payload:
                    try:
                        json.loads(payload)
                    except json.JSONDecodeError as exc:
                        report.error(
                            f"{rel}:{start}: json 代码块不是合法 JSON（{exc.msg}，第 {exc.lineno} 行）"
                        )
            lang = ""
            continue
        if in_fence:
            body.append(line)
    if in_fence:
        report.error(f"{rel}:{start}: 代码块未闭合")


def check_headings(path: Path, rel: str, lines: list[str], report: Report) -> None:
    """校验必需章节。"""
    required = REQUIRED_HEADINGS.get(rel)
    headings: list[str] = []
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            headings.append(match.group(2))
    report.stats["headings"] += len(headings)
    if not required:
        return
    for expected in required:
        if not any(expected in heading for heading in headings):
            report.error(f"{rel}: 缺少必需章节（标题需包含“{expected}”）")


def check_links(path: Path, rel: str, lines: list[str], root: Path, report: Report) -> None:
    """校验内部相对链接指向真实文件/目录。"""
    in_fence = False
    for number, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in LINK_RE.finditer(line):
            target = match.group(1).strip()
            report.stats["links"] += 1
            if target.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            if not target or "{{" in target or "$" in target:
                continue
            clean = unquote(target.split("#", 1)[0]).strip()
            if not clean:
                continue
            resolved = (root / clean.lstrip("/")) if clean.startswith("/") else (path.parent / clean)
            try:
                resolved = resolved.resolve()
            except OSError:
                report.error(f"{rel}:{number}: 链接无法解析：{target}")
                continue
            if not resolved.exists():
                report.error(f"{rel}:{number}: 内部链接目标不存在：{target}")


def check_placeholders(rel: str, lines: list[str], report: Report) -> None:
    """禁止残留占位符标记。"""
    in_fence = False
    for number, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = PLACEHOLDER_RE.search(line)
        if match:
            report.error(f"{rel}:{number}: 残留占位符 {match.group(1)}")


def check_importance_length(root: Path, report: Report) -> None:
    """校验 docs/IMPORTANCE.md 首段论证中文字符数 <= 300。"""
    path = root / "docs" / "IMPORTANCE.md"
    if not path.is_file():
        report.error("缺少 docs/IMPORTANCE.md（文档重要性论证）")
        return
    text = path.read_text(encoding="utf-8")
    paragraph: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith(">"):
            continue
        if not stripped:
            if paragraph:
                break
            continue
        paragraph.append(stripped)
    argument = "".join(paragraph)
    count = len(re.findall(r"[\u4e00-\u9fff]", argument))
    report.stats["importance_cjk"] = count
    if count == 0:
        report.error("docs/IMPORTANCE.md: 未找到首段论证文本")
    elif count > 300:
        report.error(f"docs/IMPORTANCE.md: 首段论证 {count} 个中文字符，超过 300 字上限")


# ---------------------------------------------------------------- YAML


def _basic_workflow_check(rel: str, text: str, lines: list[str], report: Report) -> None:
    """不依赖 PyYAML 的结构检查。"""
    for number, line in enumerate(lines, start=1):
        if line.startswith("\t") or re.match(r"^ +\t", line):
            report.error(f"{rel}:{number}: YAML 缩进含 Tab")
    for key in ("name:", "on:", "jobs:"):
        if not any(line.strip().startswith(key) for line in lines):
            report.error(f"{rel}: 缺少顶层键 `{key}`")
    if not any("runs-on:" in line or "uses:" in line for line in lines):
        report.error(f"{rel}: 未找到 `runs-on:` 或 `uses:`，job 结构可疑")


def check_workflows(root: Path, report: Report) -> None:
    """校验 workflow YAML 编码/结构与 docs 检查任务。"""
    workflow_dir = root / ".github" / "workflows"
    if not workflow_dir.is_dir():
        report.error("缺少 .github/workflows 目录")
        return
    docs_workflow = workflow_dir / "docs.yml"
    if not docs_workflow.is_file():
        report.error("缺少 .github/workflows/docs.yml（文档检查未接入 CI）")
    try:
        import yaml  # type: ignore[import-not-found]  # 可选依赖
    except Exception:  # pragma: no cover - 环境无 PyYAML 时走结构检查
        yaml = None  # type: ignore[assignment]

    for path in sorted(workflow_dir.glob("*.yml")):
        rel = path.relative_to(root).as_posix()
        report.stats["workflows"] += 1
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            report.error(f"{rel}: 不是合法 UTF-8（{exc}）")
            continue
        lines = text.splitlines()
        if yaml is not None:
            try:
                data = yaml.safe_load(text)
            except Exception as exc:  # noqa: BLE001 - YAML 解析错误需原样报告
                report.error(f"{rel}: YAML 解析失败（{exc}）")
                continue
            if not isinstance(data, dict):
                report.error(f"{rel}: YAML 根节点不是映射")
                continue
            if "name" not in data:
                report.error(f"{rel}: 缺少 `name`")
            if "jobs" not in data or not isinstance(data.get("jobs"), dict) or not data["jobs"]:
                report.error(f"{rel}: 缺少非空 `jobs`")
            else:
                for job_name, job in data["jobs"].items():
                    if not isinstance(job, dict):
                        report.error(f"{rel}: job `{job_name}` 不是映射")
                    elif "runs-on" not in job and "uses" not in job:
                        report.error(f"{rel}: job `{job_name}` 缺少 `runs-on`/`uses`")
            if "on" not in data and True not in data:  # PyYAML 1.1 把 on 解析为布尔 True
                report.error(f"{rel}: 缺少 `on` 触发器")
        else:
            _basic_workflow_check(rel, text, lines, report)

    if docs_workflow.is_file():
        content = docs_workflow.read_text(encoding="utf-8", errors="replace")
        if "scripts/check_docs.py" not in content:
            report.error(".github/workflows/docs.yml: 未调用 scripts/check_docs.py")


# ---------------------------------------------------------------- 主流程


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="文档即代码检查")
    parser.add_argument("--root", default=".", help="仓库根目录（默认当前目录）")
    parser.add_argument("--verbose", action="store_true", help="打印每个文件的检查摘要")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not (root / "README.md").is_file():
        print(f"[ERROR] {root} 下找不到 README.md，--root 是否指向仓库根？", file=sys.stderr)
        return 2

    report = Report()
    files = collect_files(root)
    if not files:
        print("[ERROR] 未收集到任何受检文档", file=sys.stderr)
        return 2

    file_rows: list[dict[str, object]] = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        before_errors = len(report.errors)
        result = check_encoding(path, root, report)
        if result is None:
            continue
        text, lines = result
        report.stats["files"] += 1
        check_fences(rel, lines, report)
        check_headings(path, rel, lines, report)
        check_links(path, rel, lines, root, report)
        check_placeholders(rel, lines, report)
        file_rows.append(
            {
                "file": rel,
                "lines": len(lines),
                "errors": len(report.errors) - before_errors,
            }
        )

    check_workflows(root, report)
    check_importance_length(root, report)

    result_payload = {
        "ok": not report.errors,
        "stats": report.stats,
        "errors": report.errors,
        "warnings": report.warnings,
        "files": file_rows,
    }

    if args.json:
        print(json.dumps(result_payload, ensure_ascii=False, indent=2))
    else:
        if args.verbose:
            for row in file_rows:
                status = "OK" if row["errors"] == 0 else f"ERRORS={row['errors']}"
                print(f"  [{status}] {row['file']} ({row['lines']} 行)")
        for warning in report.warnings:
            print(f"[WARN] {warning}")
        for error in report.errors:
            print(f"[FAIL] {error}")
        stats = report.stats
        print(
            "文档检查{0}：{1} 个 Markdown 文件、{2} 个内部链接、{3} 个标题、"
            "{4} 个代码块、{5} 个 workflow；IMPORTANCE 首段 {8} 个中文字符；错误 {6} 个、警告 {7} 个。".format(
                "通过" if not report.errors else "失败",
                stats["files"],
                stats["links"],
                stats["headings"],
                stats["fences"],
                stats["workflows"],
                len(report.errors),
                len(report.warnings),
                stats.get("importance_cjk", 0),
            )
        )

    return 0 if not report.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
