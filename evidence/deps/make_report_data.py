"""生成 vuln-report 所需的 Markdown 表格片段（证据脚本）。"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

DEPS = Path(__file__).resolve().parent


def load(name: str) -> dict:
    """读取 JSON（兼容 BOM）。"""
    return json.loads((DEPS / name).read_text(encoding="utf-8-sig"))


def advisory_ids(advisories: list[dict]) -> str:
    """从 advisory URL 中抽取 GHSA 编号，附 CVE（若有）。"""
    ids = []
    for adv in advisories:
        url = adv.get("url") or ""
        if "GHSA-" in url:
            ids.append(url.rsplit("/", 1)[-1])
        title = adv.get("title") or ""
        if "CVE-" in title:
            ids.append("CVE-" + title.split("CVE-", 1)[1].split()[0].strip("，,.;:)）"))
    return ", ".join(dict.fromkeys(ids)) or "-"


def main() -> None:
    """生成 Markdown 片段并写入 report-data.md（UTF-8）。"""
    buffer = io.StringIO()
    sys.stdout = buffer
    analysis = load("dependency-analysis.json")
    npm = analysis["npm_audit"]
    pip = analysis["pip_audit"]
    after = load("dependabot/npm-audit-after.json")
    after_vulns = after.get("vulnerabilities") or {}
    before_vulns = {row["package"]: row for row in npm["packages"]}

    print("## npm 全部漏洞（按严重级别）\n")
    print("| # | 包 | 级别 | 直接依赖 | 可修复 | GHSA/CVE |")
    print("|---|---|---|---|---|---|")
    for idx, row in enumerate(npm["packages"], 1):
        print(f"| {idx} | {row['package']} | {row['severity']} | {'是' if row['is_direct'] else '否'} | {'是' if row['fix_available'] else '否'} | {advisory_ids(row['advisories'])} |")

    print("\n## 升级后已消除的漏洞\n")
    removed = [name for name in before_vulns if name not in after_vulns]
    print("| 包 | 升级前级别 | 升级后 |")
    print("|---|---|---|")
    for name in removed:
        print(f"| {name} | {before_vulns[name]['severity']} | 已消除 |")

    print("\n## 升级后仍存在的直接依赖漏洞\n")
    print("| 包 | 级别 | 范围 | 可修复 |")
    print("|---|---|---|---|")
    for name, item in after_vulns.items():
        if item.get("isDirect"):
            print(f"| {name} | {item.get('severity')} | {item.get('range')} | {item.get('fixAvailable')} |")

    print("\n## pip-audit 漏洞包\n")
    print("| 包 | 版本 | 漏洞数 | 代表性编号（前 3） | 修复版本 |")
    print("|---|---|---|---|---|")
    for pkg in pip["packages"]:
        ids = []
        for item in pkg["ids"][:3]:
            ids.extend(item["aliases"][:2] or [item["id"]])
        fix = pkg["ids"][0]["fix_versions"]
        print(f"| {pkg['name']} | {pkg['version']} | {pkg['vuln_count']} | {', '.join(dict.fromkeys(ids))} | {', '.join(fix) or '-'} |")

    print("\n## 重复版本（>1 个版本）\n")
    print("| 包 | 版本 |")
    print("|---|---|")
    for name, versions in analysis["npm_tree"]["duplicate_versions"]:
        print(f"| {name} | {', '.join(versions)} |")

    licenses = analysis["licenses"]
    print("\n## 许可证分布\n")
    print("| 许可证 | 包数 |")
    print("|---|---|")
    for lic, count in licenses["distribution"].items():
        print(f"| {lic} | {count} |")
    print(f"\n扫描包数：{licenses['scanned_packages']}；需关注（GPL/AGPL/UNKNOWN 等）：{len(licenses['flagged'])}")

    print("\n## 关键数字\n")
    tree = analysis["npm_tree"]
    print(f"- npm 树节点：{tree['total_nodes']}，唯一包：{tree['unique_packages']}，直接依赖：{tree['direct_dependencies']}，传递：{tree['transitive_packages']}，最大深度：{tree['max_depth']}")
    print(f"- npm audit：{npm['metadata']['vulnerabilities']}")
    print(f"- 升级后 npm audit：{after.get('metadata', {}).get('vulnerabilities')}")
    print(f"- pip-audit：{pip['total_packages']} 个包中 {pip['packages_with_vulns']} 个有漏洞，共 {pip['total_vulns']} 条")

    text = buffer.getvalue()
    (DEPS / "report-data.md").write_text(text, encoding="utf-8")
    sys.stdout = sys.__stdout__
    print(f"written: {DEPS / 'report-data.md'} ({len(text)} chars)")


if __name__ == "__main__":
    main()
