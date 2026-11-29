"""工单状态机与统计测试。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.domain.work_order import (
    ALERT_STATUS_CANCELLED,
    ALERT_STATUS_CLOSED,
    ALERT_STATUS_OPEN,
    ALERT_STATUS_PROCESSING,
    STATUS_ASSIGNED,
    STATUS_CANCELLED,
    STATUS_CLOSED,
    STATUS_CREATED,
    STATUS_IN_PROGRESS,
    WorkOrder,
    WorkOrderError,
    WorkOrderPermissionError,
    WorkOrderStateError,
    WorkOrderValidationError,
    compute_stats,
    create_work_order,
    derive_alert_status,
    priority_for_level,
)

BASE = datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc)
ADMIN = {"id": 4, "role": "admin", "username": "admin"}
EXPERT = {"id": 3, "role": "expert", "username": "expert"}
OPERATOR = {"id": 2, "role": "operator", "username": "operator"}
FARMER = {"id": 1, "role": "user", "username": "farmer"}


def _order(order_id="wo-1", plot="A-03", pest="稻飞虱", level="high", created=BASE) -> WorkOrder:
    return create_work_order(
        order_id=order_id,
        alert_id="alert-1",
        plot_id=plot,
        pest_name=pest,
        risk_level=level,
        created_by=1,
        now=created,
    )


def test_create_work_order_defaults_and_priority():
    order = create_work_order(
        order_id="wo-1",
        alert_id="alert-1",
        plot_id="A-03",
        pest_name="稻飞虱",
        risk_level="severe",
        created_by=1,
        now=BASE,
    )
    assert order.status == STATUS_CREATED
    assert order.priority == 1
    assert order.title == "A-03 稻飞虱处置工单"
    assert order.created_at == BASE
    assert priority_for_level("low") == 4
    assert priority_for_level("medium") == 3
    assert priority_for_level("high") == 2
    assert priority_for_level("severe") == 1
    with pytest.raises(WorkOrderError):
        create_work_order(
            order_id="x",
            alert_id=None,
            plot_id="",
            pest_name="稻飞虱",
            risk_level="high",
            created_by=1,
        )
    with pytest.raises(WorkOrderError):
        create_work_order(
            order_id="x",
            alert_id=None,
            plot_id="A-1",
            pest_name="稻飞虱",
            risk_level="high",
            created_by=1,
            priority=9,
        )


def test_assign_success_sets_due_at_and_status():
    order = _order()
    order.assign(EXPERT, 2, assignee_name="operator", assignee_role="operator", now=BASE)
    assert order.status == STATUS_ASSIGNED
    assert order.assignee_id == 2
    assert order.assignee_role == "operator"
    assert order.assigned_at == BASE
    assert order.due_at == BASE + timedelta(hours=24)


def test_assign_permission_and_state_errors():
    order = _order()
    with pytest.raises(WorkOrderError, match="仅管理员或农技专家"):
        order.assign(OPERATOR, 2, now=BASE)
    order.assign(ADMIN, 2, now=BASE)
    with pytest.raises(WorkOrderError, match="仅待指派状态"):
        order.assign(ADMIN, 3, now=BASE)
    with pytest.raises(WorkOrderError, match="操作员或农技专家"):
        _order("wo-2").assign(ADMIN, 2, assignee_role="user", now=BASE)
    with pytest.raises(WorkOrderError, match="必须指定处置人"):
        _order("wo-3").assign(ADMIN, None, now=BASE)  # type: ignore[arg-type]


def test_submit_review_success_and_record():
    order = _order()
    order.assign(EXPERT, 2, now=BASE)
    order.submit_review(
        OPERATOR,
        notes="已现场复核，稻丛基部虫量偏高",
        sample_points=5,
        observed_count=52,
        photos_before=["/before-1.jpg"],
        now=BASE + timedelta(hours=2),
    )
    assert order.status == STATUS_IN_PROGRESS
    assert order.review_record["sample_points"] == 5
    assert order.review_record["observed_count"] == 52
    assert order.review_record["reviewer_id"] == 2
    assert order.photos_before == ["/before-1.jpg"]


def test_submit_review_validation_errors():
    order = _order()
    order.assign(EXPERT, 2, now=BASE)
    with pytest.raises(WorkOrderError, match="仅被指派人"):
        order.submit_review(EXPERT, notes="x", sample_points=1)
    with pytest.raises(WorkOrderError, match="复核记录不能为空"):
        order.submit_review(OPERATOR, notes="  ", sample_points=1)
    with pytest.raises(WorkOrderError, match="采样点数"):
        order.submit_review(OPERATOR, notes="x", sample_points=0)
    with pytest.raises(WorkOrderError, match="不能为负数"):
        order.submit_review(OPERATOR, notes="x", sample_points=1, observed_count=-2)
    order.submit_review(OPERATOR, notes="x", sample_points=1)
    with pytest.raises(WorkOrderError, match="仅已指派状态"):
        order.submit_review(OPERATOR, notes="x", sample_points=1)


def test_add_after_photo_rules():
    order = _order()
    order.assign(EXPERT, 2, now=BASE)
    with pytest.raises(WorkOrderError, match="仅处置中状态"):
        order.add_after_photo(OPERATOR, "/after.jpg")
    order.submit_review(OPERATOR, notes="ok", sample_points=3, now=BASE)
    with pytest.raises(WorkOrderError, match="仅被指派人"):
        order.add_after_photo(EXPERT, "/after.jpg")
    with pytest.raises(WorkOrderError, match="照片地址不能为空"):
        order.add_after_photo(OPERATOR, "  ")
    order.add_after_photo(OPERATOR, "/after-1.jpg")
    assert order.photos_after == ["/after-1.jpg"]


def test_close_success_and_effectiveness_validation():
    order = _order()
    order.assign(EXPERT, 2, now=BASE)
    order.submit_review(OPERATOR, notes="ok", sample_points=3, now=BASE)
    order.add_after_photo(OPERATOR, "/after.jpg", now=BASE)
    with pytest.raises(WorkOrderValidationError, match="improved/unchanged/worse"):
        order.close(OPERATOR, effectiveness="unknown", now=BASE)
    with pytest.raises(WorkOrderStateError, match="仅处置中状态"):
        _order("wo-2").close(OPERATOR, effectiveness="improved", now=BASE)
    order.close(
        OPERATOR,
        effectiveness="improved",
        close_note="处置完成",
        now=BASE + timedelta(hours=8),
    )
    assert order.status == STATUS_CLOSED
    assert order.effectiveness == "improved"
    assert order.close_note == "处置完成"
    assert order.closed_at == BASE + timedelta(hours=8)


def test_cancel_rules():
    order = _order()
    with pytest.raises(WorkOrderError, match="仅管理员"):
        order.cancel(EXPERT, "重复工单")
    with pytest.raises(WorkOrderError, match="取消原因不能为空"):
        order.cancel(ADMIN, "   ")
    order.cancel(ADMIN, "重复工单", now=BASE)
    assert order.status == STATUS_CANCELLED
    assert order.cancel_reason == "重复工单"
    with pytest.raises(WorkOrderError, match="已关闭或已取消"):
        order.cancel(ADMIN, "再次取消")


def test_compute_stats():
    o1 = _order("wo-1", plot="A-03", pest="稻飞虱", created=BASE)
    o1.assign(EXPERT, 2, now=BASE)
    o1.submit_review(OPERATOR, notes="ok", sample_points=3, now=BASE + timedelta(hours=1))
    o1.add_after_photo(OPERATOR, "/after-1.jpg", now=BASE + timedelta(hours=2))
    o1.close(OPERATOR, effectiveness="improved", now=BASE + timedelta(hours=10))

    o2 = _order("wo-2", plot="A-03", pest="稻飞虱", created=BASE + timedelta(days=1))
    o2.assign(EXPERT, 2, now=BASE + timedelta(days=1))
    o2.submit_review(OPERATOR, notes="ok", sample_points=3, now=BASE + timedelta(days=1, hours=1))
    o2.add_after_photo(OPERATOR, "/after-2.jpg", now=BASE + timedelta(days=1, hours=2))
    o2.close(OPERATOR, effectiveness="worse", now=BASE + timedelta(days=1, hours=30))

    o3 = _order("wo-3", plot="B-01", pest="玉米螟", created=BASE)
    o3.cancel(ADMIN, "重复预警")

    o4 = _order("wo-4", plot="C-02", pest="蚜虫", created=BASE)
    o4.assign(EXPERT, 2, now=BASE)

    stats = compute_stats([o1, o2, o3, o4], now=BASE + timedelta(days=2))
    assert stats["total"] == 4
    assert stats["active_total"] == 3
    assert stats["closed"] == 2
    assert stats["cancelled"] == 1
    assert stats["completion_rate"] == pytest.approx(2 / 3, rel=1e-3)
    assert stats["average_close_hours"] == pytest.approx(20.0)
    assert stats["effectiveness_distribution"] == {"improved": 1, "unchanged": 0, "worse": 1}
    assert stats["overdue_count"] == 2
    assert stats["status_distribution"]["closed"] == 2
    assert stats["repeated_alerts"] == [
        {"plot_id": "A-03", "pest_name": "稻飞虱", "count": 2, "window_days": 7}
    ]


def test_compute_stats_empty():
    stats = compute_stats([])
    assert stats["total"] == 0
    assert stats["completion_rate"] == 0.0
    assert stats["average_close_hours"] == 0.0
    assert stats["repeated_alerts"] == []


def test_work_order_error_is_value_error():
    assert issubclass(WorkOrderError, ValueError)
    assert WorkOrderError.http_status == 400
    assert WorkOrderPermissionError.http_status == 403
    assert WorkOrderStateError.http_status == 400
    assert WorkOrderValidationError.http_status == 400
    assert issubclass(WorkOrderPermissionError, WorkOrderError)
    assert issubclass(WorkOrderStateError, WorkOrderError)
    assert issubclass(WorkOrderValidationError, WorkOrderError)


def test_close_requires_assignee_or_admin_and_evidence():
    order = _order()
    order.assign(EXPERT, 2, now=BASE)
    order.submit_review(OPERATOR, notes="ok", sample_points=3, now=BASE)

    with pytest.raises(WorkOrderPermissionError, match="仅被指派人或管理员"):
        order.close(EXPERT, effectiveness="improved", now=BASE)
    with pytest.raises(WorkOrderValidationError, match="处置后照片"):
        order.close(OPERATOR, effectiveness="improved", now=BASE)

    order.add_after_photo(OPERATOR, "/after.jpg", now=BASE)
    # admin 不受“被指派人”限制，但仍必须有复核与照片
    order.close(ADMIN, effectiveness="improved", now=BASE)
    assert order.status == STATUS_CLOSED

    missing_review = _order("wo-review")
    missing_review.assign(EXPERT, 2, now=BASE)
    missing_review.status = STATUS_IN_PROGRESS
    missing_review.photos_after = ["/after.jpg"]
    with pytest.raises(WorkOrderValidationError, match="复核记录"):
        missing_review.close(OPERATOR, effectiveness="improved", now=BASE)


def test_derive_alert_status_state_machine():
    assert derive_alert_status([]) == ALERT_STATUS_OPEN
    assert derive_alert_status([STATUS_CREATED]) == ALERT_STATUS_PROCESSING
    assert derive_alert_status([STATUS_ASSIGNED, STATUS_CLOSED]) == ALERT_STATUS_PROCESSING
    assert derive_alert_status([STATUS_IN_PROGRESS]) == ALERT_STATUS_PROCESSING
    assert derive_alert_status([STATUS_CLOSED]) == ALERT_STATUS_CLOSED
    assert derive_alert_status([STATUS_CANCELLED]) == ALERT_STATUS_CANCELLED
    assert derive_alert_status([STATUS_CLOSED, STATUS_CANCELLED]) == ALERT_STATUS_CLOSED


def test_to_dict_serializes_times_and_labels():
    order = _order()
    order.assign(ADMIN, 2, now=BASE)
    payload = order.to_dict()
    assert payload["status"] == STATUS_ASSIGNED
    assert payload["status_label"] == "已指派"
    assert payload["risk_level_label"] == "高风险"
    assert payload["due_at"] == (BASE + timedelta(hours=24)).isoformat()
