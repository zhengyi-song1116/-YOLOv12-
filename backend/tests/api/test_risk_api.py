"""风险评估与预警 API 测试。"""
from __future__ import annotations

import pytest

BASE_PAYLOAD = {
    "plot_id": "A-03",
    "crop": "水稻",
    "growth_stage": "分蘖期",
    "items": [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
    "history": [
        {"date": "2026-11-22", "count": 12},
        {"date": "2026-11-24", "count": 18},
        {"date": "2026-11-26", "count": 31},
    ],
    "temperature": 28.0,
    "humidity": 85.0,
}


def test_assess_success_for_farmer_role(client_factory):
    client = client_factory("user")
    response = client.post("/api/risk/assess", json=BASE_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()
    advice = body["advice"]
    assert body["alert_id"]
    assert advice["pest_name"] == "稻飞虱"
    assert advice["risk_level"] == "severe"
    assert advice["risk_score"] == 98
    assert advice["branch"] == "sudden_rise"
    assert len(advice["sections"]) == 6
    assert advice["disclaimer"] == "具体防治措施应遵循当地植保部门和农药标签要求。"
    assert advice["llm_status"] == "fallback_no_key"
    assert body["role_view"]["role"] == "farmer"
    assert body["role_view"]["visible_sections"] == [
        "risk_judgment",
        "immediate_actions",
        "monitoring_plan",
        "escalation",
    ]
    assert "factor_breakdown" not in body["role_view"]


def test_assess_role_views_for_expert_and_admin(client_factory):
    expert = client_factory("expert").post("/api/risk/assess", json=BASE_PAYLOAD).json()
    assert expert["role_view"]["role"] == "expert"
    assert expert["role_view"]["factor_breakdown"]["raw_score"] > 0
    assert expert["role_view"]["sources"]

    admin = client_factory("admin").post("/api/risk/assess", json=BASE_PAYLOAD).json()
    assert admin["role_view"]["role"] == "admin"
    assert admin["role_view"]["admin_notes"]
    assert admin["role_view"]["factor_breakdown"]


@pytest.mark.parametrize(
    "patch,detail",
    [
        ({"items": []}, "至少需要一个害虫检测项"),
        ({"plot_id": " "}, "地块编号不能为空"),
        ({"crop": ""}, "作物不能为空"),
        ({"growth_stage": ""}, "生育期不能为空"),
        ({"items": [{"pest_name": "稻飞虱", "count": -3, "confidence": 0.9}]}, "检测数量不能为负数"),
        ({"items": [{"pest_name": "稻飞虱", "count": 3, "confidence": 1.2}]}, "识别置信度必须在 0 到 1 之间"),
        ({"items": [{"pest_name": "稻飞虱", "count": 3, "confidence": -0.2}]}, "识别置信度必须在 0 到 1 之间"),
        ({"items": [{"pest_name": " ", "count": 3, "confidence": 0.9}]}, "害虫名称不能为空"),
        ({"history": [{"date": "2026-11-22", "count": -4}]}, "历史检测数量不能为负数"),
    ],
)
def test_assess_validation_errors(client_factory, patch, detail):
    client = client_factory("expert")
    payload = dict(BASE_PAYLOAD)
    payload.update(patch)
    response = client.post("/api/risk/assess", json=payload)
    assert response.status_code == 400, response.text
    assert detail in response.json()["detail"]


def test_assess_detection_not_found(client_factory):
    client = client_factory("expert")
    response = client.post("/api/risk/assess", json={**BASE_PAYLOAD, "detection_id": "999999"})
    assert response.status_code == 404
    assert "检测记录不存在" in response.json()["detail"]


def test_assess_from_detection_results(client_factory, detection_id):
    client = client_factory("expert")
    payload = {
        "plot_id": "A-03",
        "crop": "水稻",
        "growth_stage": "分蘖期",
        "detection_id": detection_id,
        "items": [],
    }
    response = client.post("/api/risk/assess", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["advice"]["detection_id"] == detection_id
    assert body["advice"]["pest_name"] == "rice leaf roller"
    counts = {item["pest_name"]: item["count"] for item in body["assessment"]["items"]}
    assert counts["rice leaf roller"] == 2
    assert counts["aphids"] == 1


def test_assess_merges_detection_and_manual_items(client_factory, detection_id):
    client = client_factory("expert")
    payload = {
        "plot_id": "A-03",
        "crop": "水稻",
        "growth_stage": "分蘖期",
        "detection_id": detection_id,
        "items": [{"pest_name": "稻纵卷叶螟", "count": 1, "confidence": 0.7}],
    }
    body = client.post("/api/risk/assess", json=payload).json()
    merged = {
        item["pest_name"]: item["count"] for item in body["assessment"]["items"]
    }
    assert merged["rice leaf roller"] == 3


def test_assess_ignores_future_history(client_factory):
    client = client_factory("expert")
    payload = {
        **BASE_PAYLOAD,
        "history": [
            {"date": "2026-11-22", "count": 12},
            {"date": "2030-01-01", "count": 500},
        ],
    }
    body = client.post("/api/risk/assess", json=payload).json()
    assert [point["date"] for point in body["advice"]["trend_series"]] == ["2026-11-22"]


def test_alerts_visibility_by_role(client_factory):
    farmer = client_factory("user")
    first = farmer.post("/api/risk/assess", json=BASE_PAYLOAD).json()
    farmer.post("/api/risk/assess", json={**BASE_PAYLOAD, "plot_id": "A-04"}).json()

    operator = client_factory("operator")
    second = operator.post("/api/risk/assess", json={**BASE_PAYLOAD, "plot_id": "B-01"}).json()

    farmer_list = farmer.get("/api/risk/alerts").json()
    assert farmer_list["total"] == 2
    assert all(item["created_by"] == 1 for item in farmer_list["items"])

    operator_list = operator.get("/api/risk/alerts").json()
    assert operator_list["total"] == 3

    expert_list = client_factory("expert").get("/api/risk/alerts", params={"limit": 200}).json()
    assert expert_list["total"] == 3

    severe_only = farmer.get("/api/risk/alerts", params={"level": "severe"}).json()
    assert severe_only["total"] == 2

    filtered = operator.get("/api/risk/alerts", params={"plot_id": "B-01"}).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["id"] == second["alert_id"]

    assert first["alert_id"] != second["alert_id"]


def test_alert_detail_permissions(client_factory):
    farmer = client_factory("user")
    own = farmer.post("/api/risk/assess", json=BASE_PAYLOAD).json()
    operator = client_factory("operator")
    other = operator.post("/api/risk/assess", json={**BASE_PAYLOAD, "plot_id": "B-02"}).json()

    response = farmer.get(f"/api/risk/alerts/{own['alert_id']}")
    assert response.status_code == 200
    detail = response.json()
    assert detail["advice"]["sections"]
    assert detail["role_view"]["role"] == "farmer"
    assert detail["history"]

    forbidden = farmer.get(f"/api/risk/alerts/{other['alert_id']}")
    assert forbidden.status_code == 403

    expert = client_factory("expert").get(f"/api/risk/alerts/{other['alert_id']}")
    assert expert.status_code == 200
    assert expert.json()["role_view"]["role"] == "expert"

    missing = farmer.get("/api/risk/alerts/not-exists")
    assert missing.status_code == 404


def test_region_summary_permissions_and_payload(client_factory):
    farmer = client_factory("user")
    farmer.post("/api/risk/assess", json=BASE_PAYLOAD)
    farmer.post("/api/risk/assess", json={**BASE_PAYLOAD, "plot_id": "A-04", "risk_score": 1})

    admin_response = client_factory("admin").get("/api/risk/region-summary", params={"days": 7})
    assert admin_response.status_code == 200
    body = admin_response.json()
    assert body["days"] == 7
    assert body["total_alerts"] == 2
    assert body["level_distribution"]["severe"] == 2
    assert body["plot_ranking"]
    assert body["work_order_stats"]["total"] == 0
    assert body["resource_suggestions"]

    operator_response = client_factory("operator").get("/api/risk/region-summary")
    assert operator_response.status_code == 200

    assert client_factory("expert").get("/api/risk/region-summary").status_code == 403
    assert farmer.get("/api/risk/region-summary").status_code == 403
