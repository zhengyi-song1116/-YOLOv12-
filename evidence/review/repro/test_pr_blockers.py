"""t10 评审复现用例（不修改业务源码；位于 evidence/review/repro，按契约期望断言，当前 PR 下应失败）。

运行（cwd=D:/dsstudy/yolopest/backend，PYTHONPATH 含 backend）：
  D:\\anaconda\\envs\\yolov12\\python.exe -m pytest ..\\evidence\\review\\repro\\test_pr_blockers.py -p tests.api.conftest -q

用例对应评审意见：
- PR-R1：关闭工单必须由被指派人执行，且必须已有处置后照片（契约 §4.6）。
- PR-R2：指派不得通过客户端传入 assignee_role 把普通用户伪装成 operator/expert。
- PR-R3：正常闭环（指派人复核+上传照片+关闭）应成功，作为对照。
"""
from __future__ import annotations


def _setup_order(client_factory, alert_factory):
    """expert 建单并指派给 operator(2)，返回 (operator, expert, order)。"""
    operator = client_factory("operator")
    expert = client_factory("expert")
    alert = alert_factory(operator)
    order = expert.post("/api/work-orders", json={"alert_id": alert["alert_id"]}).json()
    assigned = expert.patch(
        f"/api/work-orders/{order['id']}/assign", json={"assignee_id": 2}
    )
    assert assigned.status_code == 200, assigned.text
    reviewed = operator.post(
        f"/api/work-orders/{order['id']}/review",
        json={"notes": "现场复核", "sample_points": 5, "observed_count": 20},
    )
    assert reviewed.status_code == 200, reviewed.text
    return operator, expert, order


def test_pr_r1_close_by_non_assignee_should_be_forbidden(client_factory, alert_factory):
    """契约 §4.6：仅被指派人可关闭。当前实现应返回 200（缺陷）。"""
    operator, expert, order = _setup_order(client_factory, alert_factory)
    # 先由 operator 上传一张处置后照片，使“照片前置条件”不成为干扰项
    upload = operator.post(
        f"/api/work-orders/{order['id']}/photos",
        files=[("files", ("after.jpg", b"\xff\xd8\xff\xe0demo", "image/jpeg"))],
    )
    assert upload.status_code == 200, upload.text

    response = expert.post(
        f"/api/work-orders/{order['id']}/close",
        json={"close_note": "非指派人关闭", "effectiveness": "improved"},
    )
    assert response.status_code == 403, (
        f"非被指派人关闭应被拒绝，实际 {response.status_code}: {response.text}"
    )


def test_pr_r1_close_without_photo_should_be_rejected(client_factory, alert_factory):
    """契约 §4.6：关闭要求 photos_after 至少 1 张。当前实现应返回 200（缺陷）。"""
    operator, _expert, order = _setup_order(client_factory, alert_factory)
    response = operator.post(
        f"/api/work-orders/{order['id']}/close",
        json={"close_note": "无照片关闭", "effectiveness": "improved"},
    )
    assert response.status_code == 400, (
        f"无处置后照片关闭应被拒绝，实际 {response.status_code}: {response.text}"
    )


def test_pr_r2_assign_role_spoof_should_be_rejected(client_factory, alert_factory):
    """指派接口不得用客户端 assignee_role 覆盖目标用户真实角色（farmer id=1）。"""
    operator = client_factory("operator")
    expert = client_factory("expert")
    alert = alert_factory(operator)
    order = expert.post("/api/work-orders", json={"alert_id": alert["alert_id"]}).json()

    response = expert.patch(
        f"/api/work-orders/{order['id']}/assign",
        json={"assignee_id": 1, "assignee_role": "operator"},
    )
    assert response.status_code == 400, (
        f"把普通用户伪装为 operator 应被拒绝，实际 {response.status_code}: {response.text}"
    )


def test_pr_r3_normal_close_is_allowed_control(client_factory, alert_factory):
    """对照：被指派人上传照片后关闭应成功（防止修复过度）。"""
    operator, _expert, order = _setup_order(client_factory, alert_factory)
    upload = operator.post(
        f"/api/work-orders/{order['id']}/photos",
        files=[("files", ("after.jpg", b"\xff\xd8\xff\xe0demo", "image/jpeg"))],
    )
    assert upload.status_code == 200, upload.text
    response = operator.post(
        f"/api/work-orders/{order['id']}/close",
        json={"close_note": "正常关闭", "effectiveness": "improved"},
    )
    assert response.status_code == 200, response.text

