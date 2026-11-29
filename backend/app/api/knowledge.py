"""知识库查询接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.roles import require_user
from app.domain.knowledge import KnowledgeBase, KnowledgeEntry, get_knowledge
from app.schemas.knowledge import (
    KnowledgeEntryDetail,
    KnowledgeEntrySummary,
    KnowledgeListResponse,
)

router = APIRouter(dependencies=[Depends(require_user)])


def _summary(entry: KnowledgeEntry) -> dict:
    return {
        "id": entry.id,
        "name": entry.name,
        "display_name": entry.display_name,
        "aliases": list(entry.aliases),
        "crops": list(entry.crops),
        "hazard_weight": entry.hazard_weight,
        "symptoms": entry.symptoms,
        "thresholds": dict(entry.risk_thresholds),
        "model_labels": list(entry.model_labels),
    }


def _detail(entry: KnowledgeEntry) -> dict:
    payload = _summary(entry)
    payload.update(
        {
            "high_incidence": dict(entry.high_incidence),
            "risk_thresholds": dict(entry.risk_thresholds),
            "stage_risk": dict(entry.stage_risk),
            "measures": dict(entry.measures),
            "monitoring": entry.monitoring,
            "cautions": list(entry.cautions),
            "sources": [dict(item) for item in entry.sources],
        }
    )
    return payload


@router.get("/pests", response_model=KnowledgeListResponse)
async def list_pests(
    crop: str | None = Query(None, description="按适用作物过滤"),
    q: str | None = Query(None, description="按名称/别名/症状关键字检索"),
) -> KnowledgeListResponse:
    """返回知识库条目列表，支持作物与关键字过滤。"""
    kb: KnowledgeBase = get_knowledge()
    entries = kb.list(crop=crop, q=q)
    return KnowledgeListResponse(
        version=kb.version,
        updated_at=kb.updated_at,
        total=len(entries),
        items=[KnowledgeEntrySummary(**_summary(entry)) for entry in entries],
    )


@router.get("/pests/{id_or_name}", response_model=KnowledgeEntryDetail)
async def get_pest(id_or_name: str) -> KnowledgeEntryDetail:
    """按 id、中文名或英文别名返回单条知识库详情。"""
    kb: KnowledgeBase = get_knowledge()
    entry = kb.find(id_or_name)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"知识库未收录该害虫：{id_or_name}")
    return KnowledgeEntryDetail(**_detail(entry))
