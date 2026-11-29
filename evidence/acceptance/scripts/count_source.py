"""t15 验收：源码文件数/有效代码行与团队贡献统计（口径可复现）。

运行（仓库根）：
  python evidence/acceptance/scripts/count_source.py
输出由调用方 Tee 到 evidence/acceptance/source-metrics.log。

口径：
- 有效行 = 非空、非纯注释行；TS/TSX 处理 // 与 /* */，Python 仅跳过 # 行（docstring 计入有效行，
  偏保守，用于满足报告“≥800 行”下限即可）。
- 不含 vendored backend/ultralytics、node_modules、生成代码、测试数据。
- 团队贡献取 git diff 152762d..HEAD 的 numstat（新增/修改文件与行数，含空行/注释）。
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GROUPS = {
    "backend_app": ["backend/app/**/*.py"],
    "backend_scripts": ["backend/scripts/**/*.py"],
    "backend_tests": ["backend/tests/**/*.py"],
    "frontend_src": ["frontend/src/**/*.ts", "frontend/src/**/*.tsx"],
    "build_scripts": ["scripts/*.ps1"],
}


def effective_lines(path: Path) -> tuple[int, int, int]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    physical = effective = comments = 0
    in_block = False
    for line in text.splitlines():
        physical += 1
        stripped = line.strip()
        if not stripped:
            continue
        if in_block:
            comments += 1
            if "*/" in stripped:
                in_block = False
            continue
        if stripped.startswith("/*"):
            comments += 1
            if "*/" not in stripped:
                in_block = True
            continue
        if stripped.startswith(("#", "//", "*")):
            comments += 1
            continue
        effective += 1
    return physical, effective, comments


def main() -> int:
    print("== 源码规模（有效行口径见文件头） ==")
    summary = {}
    for name, patterns in GROUPS.items():
        files: set[Path] = set()
        for pattern in patterns:
            files |= {p for p in REPO.glob(pattern) if "__pycache__" not in str(p)}
        physical = effective = comments = 0
        for path in sorted(files):
            p, e, c = effective_lines(path)
            physical += p
            effective += e
            comments += c
        summary[name] = {
            "files": len(files),
            "physical_lines": physical,
            "effective_lines": effective,
            "comment_lines": comments,
        }
        print(f"{name:16s} files={len(files):3d} physical={physical:6d} effective={effective:6d} comments={comments:5d}")

    source_files = summary["backend_app"]["files"] + summary["frontend_src"]["files"] + summary["backend_scripts"]["files"]
    source_eff = (
        summary["backend_app"]["effective_lines"]
        + summary["frontend_src"]["effective_lines"]
        + summary["backend_scripts"]["effective_lines"]
    )
    with_build_files = source_files + summary["build_scripts"]["files"]
    with_build_eff = source_eff + summary["build_scripts"]["effective_lines"]
    print(f"\n源码合计（backend/app + frontend/src + backend/scripts）= {source_files} 文件 / {source_eff} 有效行")
    print(f"再加构建脚本 = {with_build_files} 文件 / {with_build_eff} 有效行")
    print(f"另有测试代码 backend/tests = {summary['backend_tests']['files']} 文件 / {summary['backend_tests']['effective_lines']} 有效行")

    print("\n== 团队贡献（git diff 152762d..HEAD --numstat） ==")
    out = subprocess.run(
        ["git", "diff", "--numstat", "152762d..HEAD"],
        cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="ignore",
    ).stdout
    categories = {
        "backend_app": [0, 0, 0],
        "backend_tests": [0, 0, 0],
        "frontend": [0, 0, 0],
        "docs": [0, 0, 0],
        "evidence": [0, 0, 0],
        "scripts_ci": [0, 0, 0],
        "report": [0, 0, 0],
        "other": [0, 0, 0],
    }
    rows = 0
    for line in out.splitlines():
        if not line.strip():
            continue
        added, deleted, path = line.split("\t", 2)
        rows += 1
        if path.startswith("backend/app/"):
            key = "backend_app"
        elif path.startswith("backend/tests/"):
            key = "backend_tests"
        elif path.startswith("frontend/"):
            key = "frontend"
        elif path.startswith("docs/") or path in ("README.md", "CHANGELOG.md"):
            key = "docs"
        elif path.startswith("evidence/"):
            key = "evidence"
        elif path.startswith("scripts/") or path.startswith(".github/"):
            key = "scripts_ci"
        elif path.startswith("report/"):
            key = "report"
        else:
            key = "other"
        categories[key][0] += 1
        categories[key][1] += int(added) if added.isdigit() else 0
        categories[key][2] += int(deleted) if deleted.isdigit() else 0
    for key, (files, added, deleted) in categories.items():
        print(f"{key:16s} files={files:3d} +{added:6d} -{deleted:5d}")
    code_files = categories["backend_app"][0] + categories["backend_tests"][0] + categories["frontend"][0] + categories["scripts_ci"][0]
    code_added = categories["backend_app"][1] + categories["backend_tests"][1] + categories["frontend"][1] + categories["scripts_ci"][1]
    print(f"代码类文件（backend_app+tests+frontend+scripts_ci）= {code_files} 文件，+{code_added} 行")
    print(f"总变更文件行（numstat rows）= {rows}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
