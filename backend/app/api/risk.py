"""风险评估、预警查询与区域汇总接口。"""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.roles import (
    ROLE_USER,
    effective_role,
    require_field_staff,
    require_user,
)
from app.domain.advice import AdviceContext, build_advice, project_for_role
from app.domain.knowledge import KnowledgeBase, get_knowledge, normalize_name
from app.domain.risk import RiskInputError, assess, level_label
from app.domain.work_order import compute_stats
from app.models.detection import Detection
from app.models.risk_alert import RiskAlert
from app.models.user import User
from app.models.work_order import WorkOrder
from app.schemas.risk import (
    AssessRequest,
    AssessResponse,
    RegionSummaryResponse,
    RiskAlertDetail,
    RiskAlertListResponse,
    RiskAlertRead,
)
from app.services.llm_advisor import LLMAdvisor

router = APIRouter()


def get_advisor() -> LLMAdvisor:
    """返回 DeepSeek 建议增强适配器（测试可覆盖）。"""
    return LLMAdvisor()


def _alert_dict(alert: RiskAlert) -> dict[str, Any]:
    return {
        "id": alert.id,
        "detection_id": alert.detection_id,
        "created_by": alert.created_by,
        "plot_id": alert.plot_id,
        "crop": alert.crop,
        "growth_stage": alert.growth_stage,
        "pest_name": alert.pest_name,
        "risk_level": alert.risk_level,
        "risk_level_label": level_label(alert.risk_level),
        "risk_score": alert.risk_score,
        "status": alert.status,
        "reasons": list(alert.reasons or []),
        "items": list(alert.items or []),
        "created_at": alert.created_at,
    }


def _alert_detail(alert: RiskAlert, role: str) -> dict[str, Any]:
    payload = _alert_dict(alert)
    advice = alert.advice or {}
    payload.update(
        {
            "advice": advice,
            "role_view": project_for_role(advice, role) if advice else None,
            "history": list(alert.history or []),
            "temperature": alert.temperature,
            "humidity": alert.humidity,
        }
    )
    return payload


def _canonical_name(name: str, kb: KnowledgeBase) -> str:
    entry = kb.find(name)
    return entry.id if entry is not None else normalize_name(name)


def _detection_items(detection: Detection) -> list[dict[str, Any]]:
    """把 Detection.results 聚合为按害虫名称统计的检测项。"""
    payload = detection.results or []
    if isinstance(payload, dict):
        payload = [payload]
    aggregated: dict[str, dict[str, Any]] = {}
    for row in payload:
        if not isinstance(row, dict):
            continue
        name = row.get("class") or row.get("class_name") or row.get("name") or ""
        if not name:
            continue
        try:
            confidence = float(row.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        current = aggregated.setdefault(
            str(name), {"pest_name": str(name), "count": 0, "confidence": 0.0}
        )
        current["count"] += 1
        current["confidence"] = max(current["confidence"], confidence)
    return list(aggregated.values())


def _merge_items(
    items: list[dict[str, Any]],
    detection_items: list[dict[str, Any]],
    kb: KnowledgeBase,
) -> list[dict[str, Any]]:
    """合并手工检测项与检测记录，按害虫归一化名称累计数量。"""
    merged: dict[str, dict[str, Any]] = {}

    def add(row: dict[str, Any]) -> None:
        name = str(row.get("pest_name") or "").strip()
        if not name:
            raise HTTPException(status_code=400, detail="害虫名称不能为空")
        try:
            count = int(row.get("count") or 0)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="检测数量必须为整数") from exc
        if count < 0:
            raise HTTPException(status_code=400, detail="检测数量不能为负数")
        try:
            confidence = float(row.get("confidence") or 0.0)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="识别置信度必须为数值") from exc
        if confidence < 0 or confidence > 1:
            raise HTTPException(status_code=400, detail="识别置信度必须在 0 到 1 之间")
        key = _canonical_name(name, kb)
        current = merged.setdefault(
            key,
            {"pest_name": name, "count": 0, "confidence": 0.0, "_weight": 0.0, "_score": 0.0},
        )
        weight = max(count, 1)
        current["count"] += count
        current["_weight"] += weight
        current["_score"] += confidence * weight
        if count > 0:
            current["pest_name"] = name

    for item in items:
        add(item)
    for item in detection_items:
        add(item)

    results: list[dict[str, Any]] = []
    for row in merged.values():
        weight = row.pop("_weight", 0.0) or 1.0
        score = row.pop("_score", 0.0)
        row["confidence"] = round(min(max(score / weight, 0.0), 1.0), 4)
        results.append(row)
    return results


@router.post("/assess", response_model=AssessResponse)
async def assess_risk(
    payload: AssessRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_user),
    advisor: LLMAdvisor = Depends(get_advisor),
) -> AssessResponse:
    """执行风险评估、生成建议卡并持久化预警。"""
    plot_id = (payload.plot_id or "").strip()
    crop = (payload.crop or "").strip()
    growth_stage = (payload.growth_stage or "").strip()
    if not plot_id:
        raise HTTPException(status_code=400, detail="地块编号不能为空")
    if not crop:
        raise HTTPException(status_code=400, detail="作物不能为空")
    if not growth_stage:
        raise HTTPException(status_code=400, detail="生育期不能为空")

    kb = get_knowledge()
    detection: Detection | None = None
    detection_id: int | None = None
    if payload.detection_id:
        try:
            detection_id = int(str(payload.detection_id).strip())
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="检测记录不存在") from exc
        detection = await session.get(Detection, detection_id)
        if detection is None:
            raise HTTPException(status_code=404, detail="检测记录不存在")

    items = _merge_items(
        [item.model_dump() for item in payload.items],
        _detection_items(detection) if detection is not None else [],
        kb,
    )
    if not items:
        raise HTTPException(status_code=400, detail="至少需要一个害虫检测项")

    history = [point.model_dump() for point in payload.history]
    try:
        assessment = assess(
            items,
            crop=crop,
            growth_stage=growth_stage,
            plot_id=plot_id,
            history=history,
            temperature=payload.temperature,
            humidity=payload.humidity,
            kb=kb,
        )
    except RiskInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    role = effective_role(current_user)
    context = AdviceContext(
        detection_id=str(detection_id) if detection_id is not None else None,
        plot_id=plot_id,
        crop=crop,
        growth_stage=growth_stage,
        history=tuple(assessment.trend_series),
        temperature=payload.temperature,
        humidity=payload.humidity,
    )
    advice = build_advice(context, assessment, kb=kb, role=role)
    entry = kb.find(assessment.main.pest_name)
    enriched = await asyncio.to_thread(advisor.enrich, advice, entry)
    advice["expert_notes"] = enriched.get("expert_notes")
    advice["llm_status"] = enriched.get("status")
    advice["llm_provider"] = enriched.get("provider")
    advice["llm"] = enriched

    alert = RiskAlert(
        detection_id=detection_id,
        created_by=current_user.id,
        plot_id=plot_id,
        crop=crop,
        growth_stage=growth_stage,
        pest_name=assessment.main.pest_name,
        risk_level=assessment.level,
        risk_score=assessment.score,
        status="open",
        items=[item.to_dict() for item in assessment.items],
        reasons=list(assessment.reasons),
        advice=advice,
        history=[dict(point) for point in assessment.trend_series],
        temperature=payload.temperature,
        humidity=payload.humidity,
    )
    session.add(alert)
    await session.commit()
    await session.refresh(alert)

    return AssessResponse(
        alert_id=alert.id,
        advice=advice,
        role_view=project_for_role(advice, role),
        assessment=assessment.to_dict(),
    )


@router.get("/alerts", response_model=RiskAlertListResponse)
async def list_alerts(
    level: str | None = Query(None),
    plot_id: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_user),
) -> RiskAlertListResponse:
    """查询风险预警列表，农户仅可见自己创建的预警。"""
    stmt = select(RiskAlert)
    role = effective_role(current_user)
    if role == ROLE_USER:
        stmt = stmt.where(RiskAlert.created_by == current_user.id)
    if level:
        stmt = stmt.where(RiskAlert.risk_level == level)
    if plot_id:
        stmt = stmt.where(RiskAlert.plot_id == plot_id)
    if status:
        stmt = stmt.where(RiskAlert.status == status)
    stmt = stmt.order_by(RiskAlert.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    items = [RiskAlertRead(**_alert_dict(row)) for row in rows]
    return RiskAlertListResponse(items=items, total=len(items), limit=limit)


@router.get("/alerts/{alert_id}", response_model=RiskAlertDetail)
async def get_alert(
    alert_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_user),
) -> RiskAlertDetail:
    """返回预警详情与按角色投影的建议视图。"""
    alert = await session.get(RiskAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="预警不存在")
    role = effective_role(current_user)
    if role == ROLE_USER and alert.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="无权访问该预警")
    return RiskAlertDetail(**_alert_detail(alert, role))


@router.get("/region-summary", response_model=RegionSummaryResponse)
async def region_summary(
    days: int = Query(7, ge=1, le=90),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_field_staff),
) -> RegionSummaryResponse:
    """区域风险汇总、工单完成率、重复预警与资源调度建议。"""
    role = effective_role(current_user)
    if role not in ("admin", "operator"):
        raise HTTPException(status_code=403, detail="无权访问区域风险汇总")

    since = datetime.now(timezone.utc) - timedelta(days=days)
    alert_stmt = select(RiskAlert).where(RiskAlert.created_at >= since)
    alerts = (await session.execute(alert_stmt)).scalars().all()
    level_counter: Counter[str] = Counter(alert.risk_level for alert in alerts)
    plot_counter: Counter[str] = Counter(alert.plot_id for alert in alerts)
    pair_counter: Counter[tuple[str, str]] = Counter(
        (alert.plot_id, alert.pest_name) for alert in alerts
    )

    order_stmt = select(WorkOrder).where(WorkOrder.created_at >= since)
    orders = (await session.execute(order_stmt)).scalars().all()
    stats = compute_stats(orders)
    repeated = [
        {"plot_id": plot_id, "pest_name": pest_name, "count": count, "window_days": days}
        for (plot_id, pest_name), count in pair_counter.items()
        if count >= 2
    ]
    repeated.sort(key=lambda item: (-item["count"], item["plot_id"]))

    suggestions: list[str] = []
    if level_counter.get("severe"):
        suggestions.append(
            f"近 {days} 天出现 {level_counter['severe']} 条严重预警，建议优先调度农技专家现场复核。"
        )
    if level_counter.get("high"):
        suggestions.append(
            f"高风险预警 {level_counter['high']} 条，建议按地块优先级安排处置工单。"
        )
    if stats["completion_rate"] < 0.6 and stats["active_total"] > 0:
        suggestions.append(
            f"工单完成率 {stats['completion_rate']:.0%} 偏低，建议核查逾期工单并补充处置力量。"
        )
    if repeated:
        suggestions.append(
            f"发现 {len(repeated)} 组同地块同害虫重复预警，建议核查前期处置效果并加密复查。"
        )
    if not suggestions:
        suggestions.append("当前区域风险平稳，建议维持常规监测频次。")

    return RegionSummaryResponse(
        days=days,
        total_alerts=len(alerts),
        level_distribution={level: level_counter.get(level, 0) for level in ("low", "medium", "high", "severe")},
        plot_ranking=[
            {"plot_id": plot_id, "alert_count": count} for plot_id, count in plot_counter.most_common(10)
        ],
        work_order_stats=stats,
        repeated_alerts=repeated,
        resource_suggestions=suggestions,
    )
