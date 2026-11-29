"""把证据/文档中的旧提交哈希同步为 git-filter-repo 重写后的新哈希。

- 映射来源：evidence/security/commit-map.json（filter-repo commit-map + subject）；
- 遍历 evidence/、report/、docs/、README.md、CHANGELOG.md 的文本文件；
- 替换顺序：40 位全长 → 12/10/9/8/7 位短哈希（带十六进制边界）；
- 跳过 mapping 自身（commits-before/after、commit-map、replacements）；
- 输出 evidence/security/hash-sync.log（每文件替换次数与总数，不含敏感信息）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(r"D:\dsstudy\yolopest")
SEC = REPO / "evidence" / "security"
SKIP = {
    SEC / "commits-before.txt",
    SEC / "commits-after.txt",
    SEC / "commit-map.json",
    SEC / "commit-map.txt",
    SEC / "replacements.txt",
    SEC / "hash-sync.log",
}
TEXT_EXT = {
    ".md", ".txt", ".json", ".log", ".py", ".yml", ".yaml", ".html", ".css",
    ".ts", ".tsx", ".js", ".jsx", ".ps1", ".sh", ".csv", ".xml", ".ini", ".cfg",
}


def load_pairs() -> tuple[list[tuple[str, str]], int]:
    """构造（old,new）替换对，长哈希优先，并过滤短哈希歧义。"""
    data = json.loads((SEC / "commit-map.json").read_text(encoding="utf-8"))
    commits = data["commits"]
    changed = [c for c in commits if c["old"] != c["new"]]
    pairs: list[tuple[str, str]] = []
    lengths = [40, 12, 10, 9, 8, 7]
    for length in lengths:
        seen: dict[str, str] = {}
        ambiguous: set[str] = set()
        for commit in commits:
            old = commit["old"][:length]
            new = commit["new"][:length]
            if old == new:
                continue
            if old in seen and seen[old] != new:
                ambiguous.add(old)
            seen[old] = new
        for old, new in seen.items():
            if old in ambiguous:
                continue
            pairs.append((old, new))
    return pairs, len(changed)


def main() -> None:
    """执行同步并写日志。"""
    pairs, changed_count = load_pairs()
    compiled = []
    for old, new in pairs:
        compiled.append((len(old), re.compile(rf"(?<![0-9a-f]){re.escape(old)}(?![0-9a-f])", re.IGNORECASE), new))
    compiled.sort(key=lambda item: item[0], reverse=True)

    roots = [REPO / "evidence", REPO / "report", REPO / "docs"]
    files = [REPO / "README.md", REPO / "CHANGELOG.md"]
    for root in roots:
        if root.exists():
            files.extend(p for p in root.rglob("*") if p.is_file())
    per_file: dict[str, int] = {}
    total = 0
    skipped_binary = 0
    for path in files:
        if path in SKIP or path.suffix.lower() not in TEXT_EXT:
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        utf16 = data[:2] == b"\xff\xfe"
        try:
            text = data.decode("utf-16") if utf16 else data.decode("utf-8")
        except UnicodeDecodeError:
            skipped_binary += 1
            continue
        original = text
        count = 0
        for _, pattern, new in compiled:
            text, n = pattern.subn(new, text)
            count += n
        if text != original:
            if utf16:
                path.write_bytes(text.encode("utf-16"))
            else:
                path.write_text(text, encoding="utf-8")
            per_file[str(path.relative_to(REPO))] = count
            total += count

    lines = [
        "# 提交号同步日志（t18）",
        "",
        f"- 时间：{datetime.now(timezone.utc).astimezone().isoformat()}",
        f"- 映射提交数：{changed_count}（总提交 21，未变化提交不替换）",
        f"- 替换文件数：{len(per_file)}",
        f"- 替换次数：{total}",
        f"- 跳过非 UTF-8 文件：{skipped_binary}",
        "",
        "| 文件 | 替换次数 |",
        "|---|---|",
    ]
    for name, count in sorted(per_file.items(), key=lambda kv: kv[1], reverse=True):
        lines.append(f"| {name} | {count} |")
    (SEC / "hash-sync.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"changed_commits={changed_count} files={len(per_file)} replacements={total} skipped={skipped_binary}")
    for name, count in sorted(per_file.items(), key=lambda kv: kv[1], reverse=True)[:10]:
        print(f"  {name}: {count}")
    print(f"written: {SEC / 'hash-sync.log'}")


if __name__ == "__main__":
    main()
