"""t15 验收：生成最终 zip 的条目/大小/SHA256 清单（证据用）。"""
from __future__ import annotations

import hashlib
import os
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ZIP = REPO / "dist" / "yolopest-1.0.0.zip"
OUT = REPO / "evidence" / "acceptance" / "zip-contents.txt"

data = ZIP.read_bytes()
digest = hashlib.sha256(data).hexdigest()
archive = zipfile.ZipFile(ZIP)
lines = [
    f"# {ZIP.name} size={len(data)} entries={len(archive.namelist())} sha256={digest}",
]
for name in sorted(archive.namelist()):
    payload = archive.read(name)
    lines.append(f"{name}\t{len(payload)}\t{hashlib.sha256(payload).hexdigest()}")
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"zip size={len(data)} entries={len(archive.namelist())} sha256={digest}")
print(f"manifest={OUT} bytes={os.path.getsize(OUT)}")
