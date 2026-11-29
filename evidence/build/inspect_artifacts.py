"""M3 产物一致性检查与内容清单（证据脚本）。

用法：
    python inspect_artifacts.py <zipA> <zipB> <out_json> <out_listing>

默认比较 build-4 / build-5 两个最终构建产物（排除 BUILD-INFO.txt 后逐条目比较），
并输出最终产物内容清单与排除项核验。
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
ART = BASE / "artifacts"


def entries(path: Path) -> dict[str, dict]:
    """返回 zip 内条目名 → {size, sha256}（目录条目跳过）。"""
    result: dict[str, dict] = {}
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            data = zf.read(info.filename)
            result[info.filename] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return result


def build_info(path: Path) -> str:
    """读取 BUILD-INFO.txt 文本。"""
    with zipfile.ZipFile(path) as zf:
        return zf.read("BUILD-INFO.txt").decode("utf-8")


def main() -> None:
    """执行比较并写文件。"""
    zip_a = Path(sys.argv[1]) if len(sys.argv) > 1 else ART / "yolopest-1.0.0-build4.zip"
    zip_b = Path(sys.argv[2]) if len(sys.argv) > 2 else ART / "yolopest-1.0.0-build5.zip"
    out_json = Path(sys.argv[3]) if len(sys.argv) > 3 else BASE / "artifact-compare.json"
    out_list = Path(sys.argv[4]) if len(sys.argv) > 4 else BASE / "zip-contents.txt"

    ea, eb = entries(zip_a), entries(zip_b)
    names_a, names_b = set(ea), set(eb)
    common = names_a & names_b
    differing = sorted(n for n in common if ea[n]["sha256"] != eb[n]["sha256"])
    only_a, only_b = sorted(names_a - names_b), sorted(names_b - names_a)

    top_level: dict[str, int] = {}
    for name in eb:
        top = name.split("/")[0]
        top_level[top] = top_level.get(top, 0) + 1

    summary = {
        "zip_a": {"path": str(zip_a), "entries": len(ea), "bytes": zip_a.stat().st_size},
        "zip_b": {"path": str(zip_b), "entries": len(eb), "bytes": zip_b.stat().st_size},
        "common_entries": len(common),
        "differing_entries": differing,
        "only_in_a": only_a,
        "only_in_b": only_b,
        "all_inner_files_identical_except_BUILD-INFO": differing == ["BUILD-INFO.txt"] and not only_a and not only_b,
        "build_info_a": build_info(zip_a),
        "build_info_b": build_info(zip_b),
        "top_level": top_level,
        "exclusion_checks": {
            "node_modules": not any("/node_modules/" in n or n.startswith("node_modules/") for n in eb),
            "evidence": not any(n.startswith("evidence/") for n in eb),
            "model_weights": not any("model_weights" in n for n in eb),
            "git": not any(n.startswith(".git/") for n in eb),
            "env": not any(n == ".env" or n.endswith("/.env") for n in eb),
            "backend_env_development": "backend/.env.development" not in eb,
            "frontend_dist": "frontend/dist/index.html" in eb,
        },
        "key_artifacts": {
            n: eb[n] for n in sorted(eb) if n.startswith("frontend/dist/") or n in ("VERSION", "BUILD-INFO.txt", "docs/BUILD.md", "scripts/verify.ps1")
        },
    }
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# 最终产物内容清单（dist/yolopest-1.0.0.zip）", ""]
    lines.append(f"- 条目数：{len(eb)}")
    lines.append(f"- 压缩包大小：{zip_b.stat().st_size} B")
    lines.append(f"- 与 {zip_a.name} 相比：{len(common)} 个共同条目，差异条目 {len(differing)}（{', '.join(differing)}）")
    lines.append("")
    lines.append("## 顶层条目统计")
    lines.append("")
    lines.append("| 顶层 | 条目数 |")
    lines.append("|---|---|")
    for top, count in sorted(top_level.items()):
        lines.append(f"| {top} | {count} |")
    lines.append("")
    lines.append("## 排除项核验")
    lines.append("")
    for key, ok in summary["exclusion_checks"].items():
        lines.append(f"- {key}: {'PASS' if ok else 'FAIL'}")
    lines.append("")
    lines.append("## 全部条目")
    lines.append("")
    lines.append("| 文件 | 大小(B) | SHA256 |")
    lines.append("|---|---|---|")
    for name in sorted(eb):
        lines.append(f"| {name} | {eb[name]['size']} | {eb[name]['sha256'][:16]}… |")
    out_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({k: summary[k] for k in ("zip_a", "zip_b", "common_entries", "differing_entries", "all_inner_files_identical_except_BUILD-INFO", "exclusion_checks")}, ensure_ascii=False, indent=2))
    print(f"\nwritten: {out_json}")
    print(f"written: {out_list}")


if __name__ == "__main__":
    main()
