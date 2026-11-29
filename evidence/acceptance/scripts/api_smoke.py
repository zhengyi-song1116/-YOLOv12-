"""t15 验收：FastAPI 应用装配 + TestClient 健康/鉴权冒烟（不连业务库）。

运行（cwd=backend，PYTHONPATH=backend）：
  python ..\evidence\acceptance\scripts\api_smoke.py
输出由调用方 Tee 到 evidence/acceptance/api-smoke.log。
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BACKEND = REPO / "backend"
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

EXPECTED = [
    ("GET", "/api/knowledge/pests"),
    ("GET", "/api/knowledge/pests/{id_or_name}"),
    ("POST", "/api/risk/assess"),
    ("GET", "/api/risk/alerts"),
    ("GET", "/api/risk/alerts/{alert_id}"),
    ("GET", "/api/risk/region-summary"),
    ("POST", "/api/work-orders"),
    ("GET", "/api/work-orders"),
    ("GET", "/api/work-orders/stats"),
    ("GET", "/api/work-orders/{order_id}"),
    ("PATCH", "/api/work-orders/{order_id}/assign"),
    ("POST", "/api/work-orders/{order_id}/review"),
    ("POST", "/api/work-orders/{order_id}/photos"),
    ("POST", "/api/work-orders/{order_id}/close"),
    ("POST", "/api/work-orders/{order_id}/cancel"),
]


def main_check() -> int:
    routes = [(sorted(getattr(r, "methods", []) or []), getattr(r, "path", "")) for r in main.app.routes]
    print(f"routes_total={len(routes)}")
    ok = True
    for method, path in EXPECTED:
        hit = any(method in methods and route == path for methods, route in routes)
        print(f"[{'PASS' if hit else 'FAIL'}] {method:6s} {path}")
        ok = ok and hit
    with TestClient(main.app) as client:
        health = client.get("/")
        print(f"GET / -> {health.status_code} {health.json()}")
        ok = ok and health.status_code == 200
        for path in ("/api/knowledge/pests", "/api/risk/alerts", "/api/work-orders"):
            resp = client.get(path)
            print(f"GET {path} (无 token) -> {resp.status_code} {resp.json()}")
            ok = ok and resp.status_code == 401
    print("API_SMOKE", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main_check())
