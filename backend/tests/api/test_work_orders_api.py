"""处置工单 API 测试。"""
from __future__ import annotations

import shutil

from app.api.work_orders import _DISPOSAL_DIR


def _create(client, alert_id, **extra):
    payload = {"alert_id": alert_id, **extra}
    return client.post("/api/work-orders", json=payload)


def _assign(client, order_id, assignee_id=2, **extra):
    return client.patch(
        f"/api/work-orders/{order_id}/assign",
        json={"assignee_id": assignee_id, **extra},
    )


def _review(client, order_id, **extra):
    payload = {"notes": "现场复核正常", "sample_points": 5, "observed_count": 20, **extra}
    return client.post(f"/api/work-orders/{order_id}/review", json=payload)


def _upload(client, order_id, name="after.jpg", data=b"\xff\xd8\xff\xe0demo", content_type="image/jpeg"):
    return client.post(
        f"/api/work-orders/{order_id}/photos",
        files=[("files", (name, data, content_type))],
    )


def test_create_order_from_alert(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    response = _create(expert, alert["alert_id"])
    assert response.status_code == 200, response.text
    order = response.json()
    assert order["status"] == "created"
    assert order["priority"] == 1
    assert order["alert_id"] == alert["alert_id"]
    assert order["plot_id"] == "A-03"
    assert order["pest_name"] == "稻飞虱"
    assert order["risk_level"] == "severe"
    assert order["title"]

    assert _create(client_factory("user"), alert["alert_id"]).status_code == 403


def test_create_order_validation(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    assert _create(expert, "not-exists").status_code == 404
    assert _create(expert, "").status_code == 400
    assert _create(expert, alert["alert_id"], assignee_id=9999).status_code == 404
    invalid_target = _create(expert, alert["alert_id"], assignee_id=1)
    assert invalid_target.status_code == 400
    assert "操作员或农技专家" in invalid_target.json()["detail"]
    assert _create(expert, alert["alert_id"], priority=9).status_code == 400


def test_create_order_with_assignee(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    response = _create(expert, alert["alert_id"], assignee_id=2)
    assert response.status_code == 200, response.text
    order = response.json()
    assert order["status"] == "assigned"
    assert order["assignee_id"] == 2
    assert order["assignee_role"] == "operator"
    assert order["due_at"]


def test_assign_permissions_and_transitions(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    order = _create(expert, alert["alert_id"]).json()

    forbidden = _assign(operator, order["id"])
    assert forbidden.status_code == 403

    assigned = _assign(expert, order["id"])
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"
    assert assigned.json()["assignee_id"] == 2

    again = _assign(expert, order["id"])
    assert again.status_code == 400
    assert "仅待指派状态" in again.json()["detail"]

    missing = _assign(expert, order["id"], assignee_id=9999)
    assert missing.status_code == 404
    assert _assign(expert, "not-exists").status_code == 404


def test_list_and_detail_permissions(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    order = _create(operator, alert["alert_id"]).json()

    farmer = client_factory("user")
    assert farmer.get("/api/work-orders").json()["total"] == 0
    assert farmer.get(f"/api/work-orders/{order['id']}").status_code == 403

    expert = client_factory("expert")
    listing = expert.get("/api/work-orders").json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == order["id"]

    assert expert.get("/api/work-orders", params={"status": "assigned"}).json()["total"] == 0
    assert expert.get("/api/work-orders", params={"plot_id": "A-03"}).json()["total"] == 1
    assert operator.get("/api/work-orders", params={"mine": True}).json()["total"] == 1

    detail = client_factory("admin").get(f"/api/work-orders/{order['id']}")
    assert detail.status_code == 200
    assert detail.json()["alert_summary"]["id"] == alert["alert_id"]
    assert detail.json()["alert_summary"]["pest_name"] == "稻飞虱"


def test_review_flow_and_errors(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    order = _create(expert, alert["alert_id"]).json()
    assert _review(expert, order["id"]).status_code == 403

    assigned = _assign(expert, order["id"]).json()
    assert assigned["status"] == "assigned"

    non_assignee = _review(expert, order["id"])
    assert non_assignee.status_code == 403

    assert _review(operator, order["id"], sample_points=0).status_code == 400
    assert _review(operator, order["id"], notes="  ").status_code == 400
    assert _review(operator, order["id"], observed_count=-1).status_code == 400

    reviewed = _review(operator, order["id"], photos_before=["/before.jpg"])
    assert reviewed.status_code == 200, reviewed.text
    body = reviewed.json()
    assert body["status"] == "in_progress"
    assert body["review_record"]["sample_points"] == 5
    assert body["photos_before"] == ["/before.jpg"]

    assert _review(operator, order["id"]).status_code == 400


def test_photo_upload_flow_and_validation(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    order = _create(expert, alert["alert_id"]).json()
    _assign(expert, order["id"])

    before_review = _upload(operator, order["id"])
    assert before_review.status_code == 400

    _review(operator, order["id"])

    non_assignee = _upload(expert, order["id"])
    assert non_assignee.status_code == 403

    response = _upload(operator, order["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["urls"]) == 1
    assert body["photos_after"][0] == body["urls"][0]
    stored = _DISPOSAL_DIR / order["id"] / body["urls"][0].split("/")[-1]
    assert stored.is_file()

    invalid_type = _upload(operator, order["id"], name="a.txt", data=b"abc", content_type="text/plain")
    assert invalid_type.status_code == 400
    huge = _upload(operator, order["id"], data=b"x" * (5 * 1024 * 1024 + 1))
    assert huge.status_code == 400

    shutil.rmtree(_DISPOSAL_DIR / order["id"], ignore_errors=True)


def test_close_order_and_effectiveness(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    order = _create(expert, alert["alert_id"]).json()
    _assign(expert, order["id"])
    _review(operator, order["id"])
    _upload(operator, order["id"])

    invalid = operator.post(
        f"/api/work-orders/{order['id']}/close",
        json={"close_note": "完成", "effectiveness": "unknown"},
    )
    assert invalid.status_code == 400

    response = operator.post(
        f"/api/work-orders/{order['id']}/close",
        json={"close_note": "处置完成", "effectiveness": "improved"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "closed"
    assert body["effectiveness"] == "improved"
    assert body["closed_at"]

    detail = expert.get(f"/api/work-orders/{order['id']}").json()
    assert detail["status"] == "closed"

    alert_detail = expert.get(f"/api/risk/alerts/{alert['alert_id']}").json()
    assert alert_detail["status"] == "closed"

    created_only = _create(expert, alert["alert_id"]).json()
    premature = operator.post(
        f"/api/work-orders/{created_only['id']}/close",
        json={"close_note": "提前关闭", "effectiveness": "improved"},
    )
    assert premature.status_code == 400

    shutil.rmtree(_DISPOSAL_DIR / order["id"], ignore_errors=True)


def test_cancel_rules(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    order = _create(expert, alert["alert_id"]).json()

    assert (
        operator.post(
            f"/api/work-orders/{order['id']}/cancel", json={"reason": "重复"}
        ).status_code
        == 403
    )
    assert (
        client_factory("admin")
        .post(f"/api/work-orders/{order['id']}/cancel", json={"reason": "  "})
        .status_code
        == 400
    )
    cancelled = client_factory("admin").post(
        f"/api/work-orders/{order['id']}/cancel", json={"reason": "重复预警"}
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancel_reason"] == "重复预警"

    assert (
        client_factory("admin")
        .post(f"/api/work-orders/{order['id']}/cancel", json={"reason": "再次取消"})
        .status_code
        == 400
    )


def test_work_order_stats(client_factory, alert_factory):
    operator = client_factory("operator")
    alert = alert_factory(operator)
    expert = client_factory("expert")
    order = _create(expert, alert["alert_id"]).json()
    _assign(expert, order["id"])
    _review(operator, order["id"])
    operator.post(
        f"/api/work-orders/{order['id']}/close",
        json={"close_note": "完成", "effectiveness": "improved"},
    )
    _create(expert, alert["alert_id"])

    response = operator.get("/api/work-orders/stats")
    assert response.status_code == 200, response.text
    stats = response.json()
    assert stats["total"] == 2
    assert stats["closed"] == 1
    assert stats["completion_rate"] == 0.5
    assert stats["effectiveness_distribution"]["improved"] == 1

    assert client_factory("user").get("/api/work-orders/stats").status_code == 403
    assert client_factory("expert").get("/api/work-orders/stats").status_code == 200


def test_work_order_not_found(client_factory):
    client = client_factory("admin")
    assert client.get("/api/work-orders/not-exists").status_code == 404
