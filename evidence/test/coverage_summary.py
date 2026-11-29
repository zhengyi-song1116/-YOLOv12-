"""汇总 coverage.json 中领域层与新增后端逻辑的行覆盖率。"""
from __future__ import annotations

import json
import re
from pathlib import Path

COVERAGE_JSON = Path(__file__).with_name("coverage.json")
NEW_LOGIC = [
    "app/domain/",
    "app/services/llm_advisor.py",
    "app/models/risk_alert.py",
    "app/models/work_order.py",
    "app/schemas/risk.py",
    "app/schemas/work_order.py",
    "app/schemas/knowledge.py",
    "app/api/risk.py",
    "app/api/knowledge.py",
    "app/api/work_orders.py",
    "app/core/roles.py",
]


def aggregate(files: dict, prefixes: list[str]) -> tuple[int, int, float]:
    statements = missed = 0
    for name, payload in files.items():
        normalized = re.sub(r"[\\/]+", "/", name)
        if any(normalized.startswith(prefix) for prefix in prefixes):
            statements += payload["summary"]["num_statements"]
            missed += payload["summary"]["missing_lines"]
    percent = round((statements - missed) / statements * 100, 2) if statements else 0.0
    return statements, missed, percent


def main() -> None:
    data = json.loads(COVERAGE_JSON.read_text(encoding="utf-8"))
    files = data["files"]
    print("domain:", aggregate(files, ["app/domain/"]))
    print("new-logic:", aggregate(files, NEW_LOGIC))
    print("all-app:", aggregate(files, ["app/"]))


if __name__ == "__main__":
    main()
