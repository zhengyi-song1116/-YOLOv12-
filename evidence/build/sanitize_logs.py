"""M3 安全处置：将 evidence 日志中的真实 DeepSeek Key 替换为占位符。

- 只读根 `.env` 获取真实 Key（不打印、不写回）；
- 仅扫描/改写 `evidence/` 下的文本文件（不触碰 `.env`、不重写 git 历史）；
- 输出被处理的文件清单与替换次数（不含任何 Key 片段）。
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENV = REPO / ".env"
EVIDENCE = REPO / "evidence"
PLACEHOLDER = "sk-***REDACTED***"


def load_key() -> str:
    """从 .env 读取 DEEPSEEK_API_KEY（仅内存使用）。"""
    for line in ENV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("DEEPSEEK_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def main() -> None:
    """执行脱敏并输出统计。"""
    key = load_key()
    if not key:
        print("DEEPSEEK_API_KEY not found; nothing to do")
        return
    pattern = re.compile(re.escape(key))
    changes: list[tuple[str, int]] = []
    for path in EVIDENCE.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        count = len(pattern.findall(text))
        if count:
            path.write_text(pattern.sub(PLACEHOLDER, text), encoding="utf-8")
            changes.append((str(path.relative_to(REPO)), count))
    if not changes:
        print("no occurrences found under evidence/")
    for name, count in changes:
        print(f"redacted {count} occurrence(s): {name}")
    # 复核：evidence 下不应再有真实 Key
    remaining = []
    for path in EVIDENCE.rglob("*"):
        if path.is_file():
            try:
                if key in path.read_text(encoding="utf-8", errors="ignore"):
                    remaining.append(str(path.relative_to(REPO)))
            except Exception:
                continue
    print(f"remaining_files_with_key_under_evidence={len(remaining)}")
    for name in remaining:
        print(f"  {name}")


if __name__ == "__main__":
    main()
