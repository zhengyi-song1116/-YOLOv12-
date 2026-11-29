"""工单状态机与统计。

设计契约 §4.6：状态流转、角色约束、复核记录、照片与关闭信息均由纯函数校验，
不依赖 ORM 与框架，便于单元测试。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Mapping

from app.domain.risk import LEVEL_PRIORITY, level_label

STATUS_CREATED = "created"
STATUS_ASSIGNED = "assigned"
STATUS_IN_PROGRESS = "in_progress"
STATUS_CLOSED = "closed"
STATUS_CANCELLED = "cancelled"

ALERT_STATUS_OPEN = "open"
ALERT_STATUS_PROCESSING = "processing"
ALERT_STATUS_CLOSED = "closed"
ALERT_STATUS_CANCELLED = "cancelled"
TERMINAL_ALERT_STATUSES = (ALERT_STATUS_CLOSED, ALERT_STATUS_CANCELLED)

ORDER_STATUSES = (
    STATUS_CREATED,
    STATUS_ASSIGNED,
    STATUS_IN_PROGRESS,
    STATUS_CLOSED,
    STATUS_CANCELLED,
)

EFFECTIVENESS_IMPROVED = "improved"
EFFECTIVENESS_UNCHANGED = "unchanged"
EFFECTIVENESS_WORSE = "worse"
EFFECTIVENESS_OPTIONS = (EFFECTIVENESS_IMPROVED, EFFECTIVENESS_UNCHANGED, EFFECTIVENESS_WORSE)

ROLE_ADMIN = "admin"
ROLE_EXPERT = "expert"
ROLE_OPERATOR = "operator"
ROLE_USER = "user"

DUE_HOURS = 24
REPEAT_WINDOW_DAYS = 7

STATUS_LABELS = {
    STATUS_CREATED: "待指派",
    STATUS_ASSIGNED: "已指派",
    STATUS_IN_PROGRESS: "处置中",
    STATUS_CLOSED: "已关闭",
    STATUS_CANCELLED: "已取消",
}


class WorkOrderError(ValueError):
    """工单操作非法，消息为中文，API 层按 http_status 映射 HTTP 状态码。"""

    http_status = 400
    code = "validation"


class WorkOrderPermissionError(WorkOrderError):
    """当前操作人不具备执行该工单操作的权限。"""

    http_status = 403
    code = "permission"


class WorkOrderStateError(WorkOrderError):
    """工单当前状态不允许该操作。"""

    http_status = 400
    code = "state"


class WorkOrderValidationError(WorkOrderError):
    """工单输入参数或证据前置条件不满足。"""

    http_status = 400
    code = "validation"


def derive_alert_status(order_statuses: Iterable[str]) -> str:
    """根据同一预警下所有工单状态推导预警状态。

    - 任一工单仍处于 created/assigned/in_progress → processing；
    - 否则若存在 closed → closed；
    - 否则若存在 cancelled → cancelled；
    - 没有任何工单时保持 open。
    """
    statuses = [str(status) for status in order_statuses if status]
    if not statuses:
        return ALERT_STATUS_OPEN
    if any(status in (STATUS_CREATED, STATUS_ASSIGNED, STATUS_IN_PROGRESS) for status in statuses):
        return ALERT_STATUS_PROCESSING
    if STATUS_CLOSED in statuses:
        return ALERT_STATUS_CLOSED
    if STATUS_CANCELLED in statuses:
        return ALERT_STATUS_CANCELLED
    return ALERT_STATUS_OPEN


def _now(value: datetime | None = None) -> datetime:
    """返回带 UTC 时区的当前时间，或规范传入时间。"""
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _actor_value(actor: Any, key: str, default: Any = None) -> Any:
    if actor is None:
        return default
    if isinstance(actor, Mapping):
        return actor.get(key, default)
    return getattr(actor, key, default)


def _actor_id(actor: Any) -> Any:
    return _actor_value(actor, "id")


def _actor_role(actor: Any) -> str:
    if bool(_actor_value(actor, "is_superuser", False)):
        return ROLE_ADMIN
    return str(_actor_value(actor, "role", ROLE_USER) or ROLE_USER)


def _actor_name(actor: Any) -> str | None:
    name = _actor_value(actor, "username") or _actor_value(actor, "name")
    return str(name) if name else None


def _clean(value: Any) -> str:
    return str(value or "").strip()


@dataclass
class WorkOrder:
    """处置工单领域对象。"""

    id: str
    alert_id: str | None
    plot_id: str
    pest_name: str
    risk_level: str
    title: str
    description: str = ""
    priority: int = 4
    status: str = STATUS_CREATED
    assignee_id: int | None = None
    assignee_name: str | None = None
    assignee_role: str | None = None
    created_by: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    due_at: datetime | None = None
    assigned_at: datetime | None = None
    review_record: dict[str, Any] | None = None
    photos_before: list[str] = field(default_factory=list)
    photos_after: list[str] = field(default_factory=list)
    closed_at: datetime | None = None
    close_note: str | None = None
    effectiveness: str | None = None
    cancel_reason: str | None = None

    @property
    def risk_level_label(self) -> str:
        """风险等级中文名称。"""
        return level_label(self.risk_level)

    @property
    def status_label(self) -> str:
        """工单状态中文名称。"""
        return STATUS_LABELS.get(self.status, self.status)

    def assign(
        self,
        actor: Any,
        assignee_id: int,
        *,
        assignee_name: str | None = None,
        assignee_role: str = ROLE_OPERATOR,
        now: datetime | None = None,
    ) -> "WorkOrder":
        """指派工单：仅 admin/expert 可操作，状态必须为 created。"""
        if _actor_role(actor) not in (ROLE_ADMIN, ROLE_EXPERT):
            raise WorkOrderPermissionError("仅管理员或农技专家可以指派工单")
        if self.status != STATUS_CREATED:
            raise WorkOrderStateError("仅待指派状态的工单可以指派")
        if assignee_id is None:
            raise WorkOrderValidationError("必须指定处置人")
        if assignee_role not in (ROLE_OPERATOR, ROLE_EXPERT):
            raise WorkOrderValidationError("工单只能指派给操作员或农技专家")
        moment = _now(now)
        self.assignee_id = int(assignee_id)
        self.assignee_name = assignee_name
        self.assignee_role = assignee_role
        self.assigned_at = moment
        self.due_at = moment + timedelta(hours=DUE_HOURS)
        self.status = STATUS_ASSIGNED
        return self

    def submit_review(
        self,
        actor: Any,
        *,
        notes: str,
        sample_points: int,
        observed_count: int = 0,
        photos_before: Iterable[str] | None = None,
        now: datetime | None = None,
    ) -> "WorkOrder":
        """提交现场复核记录：仅被指派人，状态必须为 assigned。"""
        if _actor_id(actor) is None or int(_actor_id(actor)) != int(self.assignee_id or -1):
            raise WorkOrderPermissionError("仅被指派人可以提交现场复核")
        if self.status != STATUS_ASSIGNED:
            raise WorkOrderStateError("仅已指派状态的工单可以提交复核")
        note_text = _clean(notes)
        if not note_text:
            raise WorkOrderValidationError("复核记录不能为空")
        try:
            sample_value = int(sample_points)
        except (TypeError, ValueError) as exc:
            raise WorkOrderValidationError("采样点数必须为整数") from exc
        if sample_value < 1:
            raise WorkOrderValidationError("采样点数必须大于等于 1")
        try:
            observed_value = int(observed_count)
        except (TypeError, ValueError) as exc:
            raise WorkOrderValidationError("现场观测数量必须为整数") from exc
        if observed_value < 0:
            raise WorkOrderValidationError("现场观测数量不能为负数")
        moment = _now(now)
        self.review_record = {
            "notes": note_text,
            "sample_points": sample_value,
            "observed_count": observed_value,
            "reviewed_at": moment.isoformat(),
            "reviewer_id": _actor_id(actor),
        }
        if photos_before:
            self.photos_before = [_clean(url) for url in photos_before if _clean(url)]
        self.status = STATUS_IN_PROGRESS
        return self

    def add_after_photo(self, actor: Any, photo_url: str, *, now: datetime | None = None) -> "WorkOrder":
        """上传处置后照片：仅被指派人，状态必须为 in_progress。"""
        if _actor_id(actor) is None or int(_actor_id(actor)) != int(self.assignee_id or -1):
            raise WorkOrderPermissionError("仅被指派人可以上传处置后照片")
        if self.status != STATUS_IN_PROGRESS:
            raise WorkOrderStateError("仅处置中状态的工单可以上传处置后照片")
        url = _clean(photo_url)
        if not url:
            raise WorkOrderValidationError("照片地址不能为空")
        self.photos_after.append(url)
        return self

    def close(
        self,
        actor: Any,
        *,
        effectiveness: str,
        close_note: str = "",
        now: datetime | None = None,
    ) -> "WorkOrder":
        """关闭工单：被指派人或管理员，状态 in_progress，且复核/照片齐备。"""
        if self.status != STATUS_IN_PROGRESS:
            raise WorkOrderStateError("仅处置中状态的工单可以关闭")
        actor_id = _actor_id(actor)
        if _actor_role(actor) != ROLE_ADMIN and (
            actor_id is None or int(actor_id) != int(self.assignee_id or -1)
        ):
            raise WorkOrderPermissionError("仅被指派人或管理员可以关闭工单")
        if not self.review_record:
            raise WorkOrderValidationError("缺少现场复核记录，不能关闭工单")
        if not self.photos_after:
            raise WorkOrderValidationError("请先上传处置后照片，不能关闭工单")
        if effectiveness not in EFFECTIVENESS_OPTIONS:
            raise WorkOrderValidationError("处置效果必须为 improved/unchanged/worse 之一")
        moment = _now(now)
        self.status = STATUS_CLOSED
        self.closed_at = moment
        self.effectiveness = effectiveness
        self.close_note = _clean(close_note) or None
        return self

    def cancel(self, actor: Any, reason: str, *, now: datetime | None = None) -> "WorkOrder":
        """取消工单：仅 admin，且必须填写取消原因。"""
        if _actor_role(actor) != ROLE_ADMIN:
            raise WorkOrderPermissionError("仅管理员可以取消工单")
        if self.status not in (STATUS_CREATED, STATUS_ASSIGNED, STATUS_IN_PROGRESS):
            raise WorkOrderStateError("已关闭或已取消的工单不能取消")
        reason_text = _clean(reason)
        if not reason_text:
            raise WorkOrderValidationError("取消原因不能为空")
        self.status = STATUS_CANCELLED
        self.cancel_reason = reason_text
        return self

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "id": self.id,
            "alert_id": self.alert_id,
            "plot_id": self.plot_id,
            "pest_name": self.pest_name,
            "risk_level": self.risk_level,
            "risk_level_label": self.risk_level_label,
            "priority": self.priority,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "status_label": self.status_label,
            "assignee_id": self.assignee_id,
            "assignee_name": self.assignee_name,
            "assignee_role": self.assignee_role,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "due_at": self.due_at.isoformat() if self.due_at else None,
            "assigned_at": self.assigned_at.isoformat() if self.assigned_at else None,
            "review_record": dict(self.review_record) if self.review_record else None,
            "photos_before": list(self.photos_before),
            "photos_after": list(self.photos_after),
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "close_note": self.close_note,
            "effectiveness": self.effectiveness,
            "cancel_reason": self.cancel_reason,
        }


def priority_for_level(level: str) -> int:
    """风险等级转换为工单优先级（1 最高）。"""
    return LEVEL_PRIORITY.get(level, 4)


def create_work_order(
    *,
    order_id: str,
    alert_id: str | None,
    plot_id: str,
    pest_name: str,
    risk_level: str,
    created_by: int | None,
    title: str | None = None,
    description: str = "",
    priority: int | None = None,
    now: datetime | None = None,
) -> WorkOrder:
    """创建待指派工单（不包含指派动作）。"""
    if not _clean(plot_id):
        raise WorkOrderValidationError("地块编号不能为空")
    if not _clean(pest_name):
        raise WorkOrderValidationError("害虫名称不能为空")
    normalized_priority = int(priority) if priority is not None else priority_for_level(risk_level)
    if normalized_priority < 1 or normalized_priority > 4:
        raise WorkOrderValidationError("工单优先级必须在 1 到 4 之间")
    return WorkOrder(
        id=order_id,
        alert_id=alert_id,
        plot_id=_clean(plot_id),
        pest_name=_clean(pest_name),
        risk_level=risk_level,
        title=_clean(title) or f"{plot_id} {pest_name}处置工单",
        description=_clean(description),
        priority=normalized_priority,
        created_by=created_by,
        created_at=_now(now),
    )


def compute_stats(
    orders: Iterable[WorkOrder | Mapping[str, Any]],
    *,
    now: datetime | None = None,
    repeat_window_days: int = REPEAT_WINDOW_DAYS,
) -> dict[str, Any]:
    """计算工单完成率、平均关闭时长、效果分布、逾期与重复预警。"""
    rows = list(orders)
    moment = _now(now)
    total = len(rows)
    cancelled = 0
    closed_rows: list[Any] = []
    status_counts: dict[str, int] = {status: 0 for status in ORDER_STATUSES}
    effectiveness: dict[str, int] = {option: 0 for option in EFFECTIVENESS_OPTIONS}
    overdue = 0

    for row in rows:
        status = _row_value(row, "status")
        status_counts[status] = status_counts.get(status, 0) + 1
        if status == STATUS_CANCELLED:
            cancelled += 1
            continue
        if status == STATUS_CLOSED:
            closed_rows.append(row)
            effect = _row_value(row, "effectiveness")
            if effect in effectiveness:
                effectiveness[effect] += 1
        due_at = _as_datetime(_row_value(row, "due_at"))
        if due_at is not None:
            if status == STATUS_CLOSED:
                closed_at = _as_datetime(_row_value(row, "closed_at"))
                if closed_at is not None and closed_at > due_at:
                    overdue += 1
            elif moment > due_at:
                overdue += 1

    active = total - cancelled
    completion_rate = round(len(closed_rows) / active, 4) if active > 0 else 0.0
    durations: list[float] = []
    for row in closed_rows:
        created_at = _as_datetime(_row_value(row, "created_at"))
        closed_at = _as_datetime(_row_value(row, "closed_at"))
        if created_at is not None and closed_at is not None:
            durations.append((closed_at - created_at).total_seconds() / 3600.0)
    average_close_hours = round(sum(durations) / len(durations), 2) if durations else 0.0

    return {
        "total": total,
        "active_total": active,
        "closed": len(closed_rows),
        "cancelled": cancelled,
        "completion_rate": completion_rate,
        "average_close_hours": average_close_hours,
        "effectiveness_distribution": effectiveness,
        "overdue_count": overdue,
        "status_distribution": status_counts,
        "repeated_alerts": _repeated_alerts(rows, window_days=repeat_window_days),
    }


def _row_value(row: Any, key: str) -> Any:
    if isinstance(row, Mapping):
        return row.get(key)
    return getattr(row, key, None)


def _as_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return _now(value)
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return _now(parsed)


def _repeated_alerts(rows: list[Any], *, window_days: int) -> list[dict[str, Any]]:
    """识别同地块同害虫在窗口期内出现 >=2 次的重复预警。"""
    groups: dict[tuple[str, str], list[datetime]] = {}
    for row in rows:
        plot_id = _clean(_row_value(row, "plot_id"))
        pest_name = _clean(_row_value(row, "pest_name"))
        created_at = _as_datetime(_row_value(row, "created_at"))
        if not plot_id or not pest_name or created_at is None:
            continue
        groups.setdefault((plot_id, pest_name), []).append(created_at)

    window = timedelta(days=window_days)
    results: list[dict[str, Any]] = []
    for (plot_id, pest_name), moments in groups.items():
        ordered = sorted(moments)
        best = 1
        for index, start in enumerate(ordered):
            count = sum(1 for item in ordered[index:] if item - start <= window)
            best = max(best, count)
        if best >= 2:
            results.append(
                {
                    "plot_id": plot_id,
                    "pest_name": pest_name,
                    "count": best,
                    "window_days": window_days,
                }
            )
    results.sort(key=lambda item: (-item["count"], item["plot_id"], item["pest_name"]))
    return results
