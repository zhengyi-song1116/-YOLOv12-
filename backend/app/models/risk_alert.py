"""风险预警 ORM 模型。"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.models.base import Base


def generate_uuid() -> str:
    """生成 36 位 UUID 字符串主键。"""
    return str(uuid.uuid4())


class RiskAlert(Base):
    """一次风险评估持久化记录。"""

    __tablename__ = "risk_alerts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    detection_id = Column(
        Integer, ForeignKey("detections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    plot_id = Column(String(64), nullable=False, index=True)
    crop = Column(String(64), nullable=False)
    growth_stage = Column(String(32), nullable=False)
    pest_name = Column(String(128), nullable=False)
    risk_level = Column(String(16), nullable=False, index=True)
    risk_score = Column(Integer, nullable=False, default=0)
    # 生命周期：open → processing → closed/cancelled，由工单集合推导（见 domain/work_order.py）
    status = Column(String(16), nullable=False, default="open", index=True)
    items = Column(JSONB, nullable=False, default=list)
    reasons = Column(JSONB, nullable=False, default=list)
    advice = Column(JSONB, nullable=True)
    history = Column(JSONB, nullable=False, default=list)
    temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
