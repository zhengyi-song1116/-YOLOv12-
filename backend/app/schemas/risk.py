"""风险评估接口 Schema。"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class HistoryPointIn(BaseModel):
    """历史检测点。"""

    date: str = ""
    count: int = 0


class AssessmentItemIn(BaseModel):
    """单条害虫检测项。"""

    pest_name: str = ""
    count: int = 0
    confidence: float = 0.0


class AssessRequest(BaseModel):
    """风险评估请求体。"""

    detection_id: Optional[str] = None
    plot_id: str = ""
    crop: str = ""
    growth_stage: str = ""
    items: list[AssessmentItemIn] = Field(default_factory=list)
    history: list[HistoryPointIn] = Field(default_factory=list)
    temperature: Optional[float] = None
    humidity: Optional[float] = None


class AssessResponse(BaseModel):
    """风险评估响应。"""

    alert_id: str
    advice: dict[str, Any]
    role_view: dict[str, Any]
    assessment: dict[str, Any] | None = None


class RiskAlertRead(BaseModel):
    """风险预警摘要。"""

    id: str
    detection_id: Optional[int] = None
    created_by: Optional[int] = None
    plot_id: str = ""
    crop: str = ""
    growth_stage: str = ""
    pest_name: str = ""
    risk_level: str = ""
    risk_level_label: str = ""
    risk_score: int = 0
    status: str = "open"
    reasons: list[str] = Field(default_factory=list)
    items: list[dict[str, Any]] = Field(default_factory=list)
    created_at: Optional[datetime] = None


class RiskAlertDetail(RiskAlertRead):
    """风险预警详情（含建议与角色视图）。"""

    advice: dict[str, Any] | None = None
    role_view: dict[str, Any] | None = None
    history: list[dict[str, Any]] = Field(default_factory=list)
    temperature: Optional[float] = None
    humidity: Optional[float] = None


class RiskAlertListResponse(BaseModel):
    """风险预警列表。"""

    items: list[RiskAlertRead]
    total: int
    limit: int


class RegionSummaryResponse(BaseModel):
    """区域风险汇总。"""

    days: int
    total_alerts: int
    level_distribution: dict[str, int]
    plot_ranking: list[dict[str, Any]]
    work_order_stats: dict[str, Any]
    repeated_alerts: list[dict[str, Any]]
    resource_suggestions: list[str]
