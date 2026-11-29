"""处置工单接口 Schema。"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class WorkOrderCreate(BaseModel):
    """由预警创建工单；终态预警（closed/cancelled）会被服务端拒绝。"""

    alert_id: str = ""
    assignee_id: Optional[int] = None
    priority: Optional[int] = None
    title: Optional[str] = None
    description: str = ""


class WorkOrderAssign(BaseModel):
    """指派工单。

    ``assignee_id`` 指向的用户角色由服务端从数据库校验，必须为 operator/expert；
    ``assignee_role`` 仅用于一致性校验，``assignee_name`` 仅为兼容旧客户端而保留、
    服务端一律使用目标用户的真实 username。
    """

    assignee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    assignee_role: Optional[str] = None


class WorkOrderReview(BaseModel):
    """现场复核记录。"""

    notes: str = ""
    sample_points: int = 0
    observed_count: int = 0
    photos_before: list[str] = Field(default_factory=list)


class WorkOrderClose(BaseModel):
    """关闭工单：服务端要求已有复核记录与至少 1 张处置后照片。"""

    close_note: str = ""
    effectiveness: str = ""


class WorkOrderCancel(BaseModel):
    """取消工单。"""

    reason: str = ""


class WorkOrderRead(BaseModel):
    """工单详情。"""

    id: str
    alert_id: Optional[str] = None
    plot_id: str = ""
    pest_name: str = ""
    risk_level: str = ""
    risk_level_label: str = ""
    priority: int = 4
    title: str = ""
    description: str = ""
    status: str = "created"
    status_label: str = ""
    assignee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    assignee_role: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    due_at: Optional[datetime] = None
    assigned_at: Optional[datetime] = None
    review_record: Optional[dict[str, Any]] = None
    photos_before: list[str] = Field(default_factory=list)
    photos_after: list[str] = Field(default_factory=list)
    closed_at: Optional[datetime] = None
    close_note: Optional[str] = None
    effectiveness: Optional[str] = None
    cancel_reason: Optional[str] = None
    alert_summary: Optional[dict[str, Any]] = None


class WorkOrderListResponse(BaseModel):
    """工单列表。"""

    items: list[WorkOrderRead]
    total: int
    limit: int


class WorkOrderStatsResponse(BaseModel):
    """工单统计。"""

    total: int
    active_total: int
    closed: int
    cancelled: int
    completion_rate: float
    average_close_hours: float
    effectiveness_distribution: dict[str, int]
    overdue_count: int
    status_distribution: dict[str, int]
    repeated_alerts: list[dict[str, Any]] = Field(default_factory=list)
