"""扫描所有 refs 可达对象（blob + commit message）与工作区，确认密钥模式已清除。

安全约束：只输出命中对象 ID/路径与计数，绝不输出命中内容或 Key 片段。
"""
from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(r"D:\dsstudy\yolopest")
SEC = REPO / "evidence" / "security"
PATTERN = re.compile(r"sk-[A-Za-z0-9]{20,}")
PATTERN_BYTES = re.compile(rb"sk-[A-Za-z0-9]{20,}")


def git(*args: str) -> bytes:
    """执行 git 命令并返回 stdout 字节。"""
    proc = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'ignore')[:200]}")
    return proc.stdout


def scan_blobs() -> tuple[int, int, list[tuple[str, str]]]:
    """扫描所有 refs 可达 blob，返回（blob 数, 字节数, 命中列表）。"""
    refs = [line for line in git("rev-list", "--objects", "--all").splitlines() if line.strip()]
    sha_to_path = {}
    for line in refs:
        sha, _, path = line.partition(b" ")
        sha_to_path.setdefault(sha.decode(), path.decode("utf-8", "ignore"))
    shas = list(sha_to_path)
    check = subprocess.run(
        ["git", "-C", str(REPO), "cat-file", "--batch-check"],
        input=("\n".join(shas) + "\n").encode(),
        capture_output=True,
        check=False,
    )
    blobs = []
    for line in check.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == b"blob":
            blobs.append(parts[0].decode())
    total_bytes = 0
    hits: list[tuple[str, str]] = []
    batch = subprocess.run(
        ["git", "-C", str(REPO), "cat-file", "--batch"],
        input=("\n".join(blobs) + "\n").encode(),
        capture_output=True,
        check=False,
    )
    data = batch.stdout
    pos = 0
    while pos < len(data):
        nl = data.find(b"\n", pos)
        if nl < 0:
            break
        header = data[pos:nl].split()
        if len(header) != 3:
            break
        sha = header[0].decode()
        size = int(header[2])
        start = nl + 1
        content = data[start:start + size]
        pos = start + size + 1
        total_bytes += size
        matched = bool(PATTERN_BYTES.search(content))
        if not matched:
            text = content.decode("utf-16", "ignore") if content[:2] == b"\xff\xfe" else content.decode("utf-8", "ignore")
            matched = bool(PATTERN.search(text))
        if matched:
            hits.append((sha, sha_to_path.get(sha, "")))
    return len(blobs), total_bytes, hits


def scan_worktree() -> list[str]:
    """扫描工作区文本文件（排除 .git/node_modules/.env）。"""
    hits = []
    for path in REPO.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", "node_modules", ".venv", ".conda"} for part in path.parts):
            continue
        if path.name == ".env" or path.name.startswith(".env."):
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        text = data.decode("utf-16", "ignore") if data[:2] == b"\xff\xfe" else data.decode("utf-8", "ignore")
        if PATTERN.search(text):
            hits.append(str(path.relative_to(REPO)))
    return hits


def main() -> int:
    """执行扫描并写日志；返回 0 表示通过。"""
    SEC.mkdir(parents=True, exist_ok=True)
    head = git("rev-parse", "HEAD").decode().strip()
    blob_count, total_bytes, blob_hits = scan_blobs()
    msg_hits = []
    for line in git("log", "--all", "--format=%H%x00%B").decode("utf-8", "ignore").splitlines():
        if PATTERN.search(line):
            msg_hits.append(line.split("\x00")[0][:40])
    worktree_hits = scan_worktree()
    ok = not blob_hits and not msg_hits and not worktree_hits
    lines = [
        "# 历史密钥清除验证（t18）",
        "",
        f"- 时间：{datetime.now(timezone.utc).astimezone().isoformat()}",
        f"- HEAD：{head}",
        f"- 扫描范围：`git rev-list --objects --all` 可达对象中的 {blob_count} 个 blob（{total_bytes} 字节）",
        f"- 扫描模式：`sk-[A-Za-z0-9]{{20,}}`（允许 `sk-***REDACTED***` 与占位符）",
        f"- commit message 命中：{len(msg_hits)}",
        f"- 工作区命中：{len(worktree_hits)}",
        f"- **blob 命中：{len(blob_hits)}**",
        "",
        f"结论：{'PASS（0 命中）' if ok else 'FAIL（存在命中，见下）'}",
    ]
    if blob_hits:
        lines.append("")
        lines.append("命中对象（仅 ID/路径）：")
        lines.extend(f"- {sha} {path}" for sha, path in blob_hits)
    if msg_hits:
        lines.append("")
        lines.append("commit message 命中：")
        lines.extend(f"- {sha}" for sha in msg_hits)
    if worktree_hits:
        lines.append("")
        lines.append("工作区命中文件：")
        lines.extend(f"- {path}" for path in worktree_hits)
    out = SEC / "verify-redaction.log"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwritten: {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
