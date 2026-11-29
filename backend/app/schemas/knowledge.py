"""知识库接口 Schema。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class KnowledgeEntrySummary(BaseModel):
    """知识库条目摘要。"""

    id: str
    name: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    crops: list[str] = Field(default_factory=list)
    hazard_weight: float = 0.8
    symptoms: str = ""
    thresholds: dict[str, float] = Field(default_factory=dict)
    model_labels: list[str] = Field(default_factory=list)


class KnowledgeEntryDetail(KnowledgeEntrySummary):
    """知识库条目详情。"""

    high_incidence: dict[str, Any] = Field(default_factory=dict)
    risk_thresholds: dict[str, float] = Field(default_factory=dict)
    stage_risk: dict[str, float] = Field(default_factory=dict)
    measures: dict[str, Any] = Field(default_factory=dict)
    monitoring: dict[str, Any] = Field(default_factory=dict)
    cautions: list[str] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class KnowledgeListResponse(BaseModel):
    """知识库列表。"""

    version: str
    updated_at: str
    total: int
    items: list[KnowledgeEntrySummary]
