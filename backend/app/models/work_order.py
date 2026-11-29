"""处置工单 ORM 模型。"""
from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.models.base import Base
from app.models.risk_alert import generate_uuid


class WorkOrder(Base):
    """检测—处置—反馈闭环中的处置工单。"""

    __tablename__ = "work_orders"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    alert_id = Column(
        String(36), ForeignKey("risk_alerts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    plot_id = Column(String(64), nullable=False, index=True)
    pest_name = Column(String(128), nullable=False)
    risk_level = Column(String(16), nullable=False)
    priority = Column(Integer, nullable=False, default=4)
    title = Column(String(200), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    status = Column(String(16), nullable=False, default="created", index=True)
    assignee_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assignee_name = Column(String(128), nullable=True)
    assignee_role = Column(String(16), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    due_at = Column(DateTime(timezone=True), nullable=True)
    assigned_at = Column(DateTime(timezone=True), nullable=True)
    review_record = Column(JSONB, nullable=True)
    photos_before = Column(JSONB, nullable=False, default=list)
    photos_after = Column(JSONB, nullable=False, default=list)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    close_note = Column(Text, nullable=True)
    effectiveness = Column(String(20), nullable=True)
    cancel_reason = Column(Text, nullable=True)
