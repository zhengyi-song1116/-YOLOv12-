"""M2 依赖治理数据汇总脚本（证据生成用，不进入运行时）。

输入：
- evidence/deps/npm-tree.json      （npm ls --all --json）
- evidence/deps/npm-audit.json     （npm audit --registry=https://registry.npmjs.org --json）
- evidence/deps/pip-audit.json     （pip-audit -r backend/requirements.txt -f json）
- frontend/package.json            （直接依赖清单）
- frontend/node_modules/**/package.json（许可证扫描）

输出：
- evidence/deps/dependency-analysis.json（机器可读汇总）
- 控制台打印 Markdown 表格所需摘要（人工写入 vuln-report.md）
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEPS = REPO / "evidence" / "deps"


def load_json(path: Path) -> dict:
    """读取 JSON，不存在时返回空字典。"""
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def walk_tree(node: dict, depth: int = 0) -> tuple[int, set[str], Counter, dict[str, set[str]]]:
    """递归 npm ls 树，返回（节点数, 唯一包名集合, 深度分布, 包名→版本集合）。"""
    nodes = 1
    names: set[str] = set()
    depths = Counter({depth: 1})
    versions: dict[str, set[str]] = defaultdict(set)
    for name, child in (node.get("dependencies") or {}).items():
        names.add(name)
        if child.get("version"):
            versions[name].add(child["version"])
        sub_nodes, sub_names, sub_depths, sub_versions = walk_tree(child, depth + 1)
        nodes += sub_nodes
        names |= sub_names
        depths.update(sub_depths)
        for pkg, vers in sub_versions.items():
            versions[pkg] |= vers
    return nodes, names, depths, versions


def scan_licenses() -> tuple[Counter, list[dict], list[dict]]:
    """扫描 frontend/node_modules 中每个包的许可证声明。"""
    counts: Counter = Counter()
    packages: list[dict] = []
    flagged: list[dict] = []
    nm = REPO / "frontend" / "node_modules"
    if not nm.exists():
        return counts, packages, flagged
    for pkg_json in nm.glob("*/package.json"):
        _collect_license(pkg_json, counts, packages, flagged)
    for pkg_json in nm.glob("@*/*/package.json"):
        _collect_license(pkg_json, counts, packages, flagged)
    return counts, packages, flagged


def _collect_license(pkg_json: Path, counts: Counter, packages: list[dict], flagged: list[dict]) -> None:
    """解析单个 package.json 的 license 字段并分类。"""
    try:
        data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return
    if not data.get("name"):
        return
    license_value = data.get("license") or data.get("licenses") or "UNKNOWN"
    if isinstance(license_value, list):
        license_value = " OR ".join(
            item.get("type", "UNKNOWN") if isinstance(item, dict) else str(item) for item in license_value
        )
    if isinstance(license_value, dict):
        license_value = license_value.get("type", "UNKNOWN")
    license_value = str(license_value)
    counts[license_value] += 1
    record = {
        "name": data.get("name"),
        "version": data.get("version"),
        "license": license_value,
    }
    packages.append(record)
    lowered = license_value.upper()
    if (
        "GPL" in lowered
        or "AGPL" in lowered
        or "SSPL" in lowered
        or license_value == "UNKNOWN"
        or "UNLICENSED" in lowered
    ):
        flagged.append(record)


def audit_summary() -> dict:
    """汇总 npm audit 数据：严重级别、直接依赖、可修复性、GHSA 明细。"""
    audit = load_json(DEPS / "npm-audit.json")
    vulns = audit.get("vulnerabilities") or {}
    rows = []
    for name, item in vulns.items():
        advisories = []
        for via in item.get("via") or []:
            if isinstance(via, dict):
                advisories.append(
                    {
                        "title": via.get("title"),
                        "url": via.get("url"),
                        "severity": via.get("severity"),
                        "range": via.get("range"),
                        "cwe": via.get("cwe"),
                    }
                )
        rows.append(
            {
                "package": name,
                "severity": item.get("severity"),
                "is_direct": item.get("isDirect"),
                "range": item.get("range"),
                "fix_available": item.get("fixAvailable"),
                "advisories": advisories,
                "effects": item.get("effects") or [],
                "nodes": item.get("nodes") or [],
            }
        )
    rows.sort(key=lambda r: ({"critical": 0, "high": 1, "moderate": 2, "low": 3}.get(r["severity"], 9), r["package"]))
    return {
        "metadata": audit.get("metadata", {}),
        "packages": rows,
        "direct_vulnerable": [r for r in rows if r["is_direct"]],
        "fixable_count": sum(1 for r in rows if r["fix_available"]),
    }


def pip_summary() -> dict:
    """汇总 pip-audit 数据：漏洞包、编号、修复版本。"""
    data = load_json(DEPS / "pip-audit.json")
    deps = []
    for dep in data.get("dependencies") or []:
        vulns = dep.get("vulns") or []
        if not vulns:
            continue
        deps.append(
            {
                "name": dep.get("name"),
                "version": dep.get("version"),
                "vuln_count": len(vulns),
                "ids": [
                    {
                        "id": v.get("id"),
                        "aliases": v.get("aliases") or [],
                        "fix_versions": v.get("fix_versions") or [],
                        "description": (v.get("description") or "")[:240],
                    }
                    for v in vulns
                ],
            }
        )
    deps.sort(key=lambda d: d["vuln_count"], reverse=True)
    return {
        "total_packages": len(data.get("dependencies") or []),
        "packages_with_vulns": len(deps),
        "total_vulns": sum(d["vuln_count"] for d in deps),
        "packages": deps,
    }


def main() -> None:
    """执行汇总并打印摘要。"""
    tree = load_json(DEPS / "npm-tree.json")
    package_json = json.loads((REPO / "frontend" / "package.json").read_text(encoding="utf-8"))
    direct = sorted(set(package_json.get("dependencies", {})) | set(package_json.get("devDependencies", {})))
    nodes, names, depths, versions = walk_tree(tree) if tree else (0, set(), Counter(), {})
    duplicates = {name: sorted(v) for name, v in versions.items() if len(v) > 1}
    dup_sorted = sorted(duplicates.items(), key=lambda kv: len(kv[1]), reverse=True)
    license_counts, license_packages, flagged = scan_licenses()

    result = {
        "npm_tree": {
            "total_nodes": nodes,
            "unique_packages": len(names),
            "direct_dependencies": len(direct),
            "direct_list": direct,
            "transitive_packages": max(len(names) - len(direct), 0),
            "max_depth": max(depths) if depths else 0,
            "depth_distribution": {str(k): v for k, v in sorted(depths.items())},
            "duplicate_package_names": len(duplicates),
            "duplicate_versions": dup_sorted[:30],
        },
        "npm_audit": audit_summary(),
        "pip_audit": pip_summary(),
        "licenses": {
            "scanned_packages": len(license_packages),
            "distribution": dict(license_counts.most_common(20)),
            "flagged": flagged,
        },
    }
    out = DEPS / "dependency-analysis.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    nt = result["npm_tree"]
    print("=== npm tree ===")
    print(f"nodes={nt['total_nodes']} unique={nt['unique_packages']} direct={nt['direct_dependencies']} "
          f"transitive={nt['transitive_packages']} max_depth={nt['max_depth']}")
    print(f"duplicate_names={nt['duplicate_package_names']}")
    for name, vers in dup_sorted[:10]:
        print(f"  {name}: {', '.join(vers)}")
    print("=== npm audit ===")
    print(result["npm_audit"]["metadata"].get("vulnerabilities"))
    print("direct:", [(r["package"], r["severity"]) for r in result["npm_audit"]["direct_vulnerable"]])
    print("=== pip audit ===")
    p = result["pip_audit"]
    print(f"packages={p['total_packages']} vulnerable_packages={p['packages_with_vulns']} vulns={p['total_vulns']}")
    for d in p["packages"]:
        print(f"  {d['name']}=={d['version']} vulns={d['vuln_count']} fix={d['ids'][0]['fix_versions']}")
    print("=== licenses ===")
    print("scanned:", result["licenses"]["scanned_packages"], "flagged:", len(flagged))
    print(dict(license_counts.most_common(10)))
    print(f"\nwritten: {out}")


if __name__ == "__main__":
    main()
