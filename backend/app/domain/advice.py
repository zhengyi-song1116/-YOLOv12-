"""处置建议卡生成与角色投影。

按设计契约 §4.3 生成固定字段 + 6 部分分区建议卡，按 §4.4 做四角色投影。
纯标准库实现，LLM 只负责补充 ``expert_notes``，不参与结构化建议生成。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.domain.knowledge import KnowledgeBase, KnowledgeEntry, get_knowledge
from app.domain.risk import LEVEL_PRIORITY, RiskAssessment, level_label

DISCLAIMER = "具体防治措施应遵循当地植保部门和农药标签要求。"

BRANCH_STANDARD = "standard"
BRANCH_LOW_CONFIDENCE = "low_confidence"
BRANCH_KB_MISSING = "kb_missing"
BRANCH_MULTI_PEST = "multi_pest"
BRANCH_SUDDEN_RISE = "sudden_rise"

RECHECK_HOURS = {
    "low": 72,
    "medium": 48,
    "high": 24,
    "severe": 12,
}

SECTION_TITLES = {
    "risk_judgment": "风险研判",
    "immediate_actions": "立即处置",
    "short_term_actions": "短期措施",
    "monitoring_plan": "复查监测计划",
    "escalation": "升级条件",
    "evidence_and_records": "证据与记录",
}

ROLE_VIEW_MAP = {
    "user": "farmer",
    "farmer": "farmer",
    "operator": "operator",
    "expert": "expert",
    "admin": "admin",
}

VISIBLE_SECTIONS = {
    "farmer": ["risk_judgment", "immediate_actions", "monitoring_plan", "escalation"],
    "operator": [
        "risk_judgment",
        "immediate_actions",
        "short_term_actions",
        "monitoring_plan",
        "evidence_and_records",
    ],
    "expert": [
        "risk_judgment",
        "immediate_actions",
        "short_term_actions",
        "monitoring_plan",
        "escalation",
        "evidence_and_records",
    ],
    "admin": [
        "risk_judgment",
        "immediate_actions",
        "short_term_actions",
        "monitoring_plan",
        "escalation",
        "evidence_and_records",
    ],
}

DETAIL_LEVELS = {
    "farmer": "brief",
    "operator": "field",
    "expert": "full",
    "admin": "full",
}


@dataclass
class AdviceContext:
    """处置建议生成所需的现场上下文。"""

    detection_id: str | None = None
    plot_id: str = ""
    crop: str = ""
    growth_stage: str = ""
    history: tuple[dict[str, Any], ...] = ()
    temperature: float | None = None
    humidity: float | None = None
    photos_before: tuple[str, ...] = ()
    photos_after: tuple[str, ...] = ()
    feedback: Mapping[str, Any] | None = None

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "AdviceContext":
        """由字典构造上下文，忽略未知字段。"""
        return cls(
            detection_id=payload.get("detection_id"),
            plot_id=str(payload.get("plot_id") or ""),
            crop=str(payload.get("crop") or ""),
            growth_stage=str(payload.get("growth_stage") or ""),
            history=tuple(payload.get("history") or ()),
            temperature=payload.get("temperature"),
            humidity=payload.get("humidity"),
            photos_before=tuple(payload.get("photos_before") or ()),
            photos_after=tuple(payload.get("photos_after") or ()),
            feedback=payload.get("feedback"),
        )


def _section(title: str, items: list[str], summary: str, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"title": title, "items": items, "summary": summary}
    payload.update(extra)
    return payload


def resolve_branch(assessment: RiskAssessment) -> str:
    """按优先级解析处置建议分支。"""
    if assessment.kb_missing:
        return BRANCH_KB_MISSING
    if assessment.main.confidence < 0.5:
        return BRANCH_LOW_CONFIDENCE
    if assessment.multi_pest:
        return BRANCH_MULTI_PEST
    if assessment.sudden_rise:
        return BRANCH_SUDDEN_RISE
    return BRANCH_STANDARD


def _trend_phrase(assessment: RiskAssessment) -> str:
    series = list(assessment.trend_series)
    if len(series) >= 3:
        tail = series[-3:]
        numbers = "、".join(str(int(item.get("count") or 0)) for item in tail)
        return f"近 3 次检测数量分别为 {numbers}，呈持续上升趋势"
    if len(series) >= 2:
        percent = int(round(assessment.main.trend_rate * 100))
        return f"近 7 天数量增长 {percent}%，呈持续上升趋势"
    return "近期检测数量呈上升趋势"


def _monitoring_plan(assessment: RiskAssessment, entry: KnowledgeEntry | None) -> dict[str, Any]:
    """构造顶层复查监测计划：知识库默认值 + 风险等级调整。"""
    plan = entry.monitoring if entry is not None else {}
    threshold = assessment.main.threshold
    sample_points = int(plan.get("sample_points") or 5)
    upgrade_above = plan.get("upgrade_if_count_above")
    if upgrade_above is None:
        upgrade_above = int(max(threshold * 3, 30))
    return {
        "recheck_after_hours": RECHECK_HOURS.get(assessment.level, 48),
        "sample_points": sample_points,
        "upgrade_if_count_above": int(upgrade_above),
    }


def _priority_list(assessment: RiskAssessment) -> list[dict[str, Any]]:
    """构造多害虫优先级列表，按风险分从高到低。"""
    ordered = sorted(assessment.items, key=lambda item: (-item.score, item.count))
    return [
        {
            "priority": index + 1,
            "pest_name": item.pest_name,
            "risk_level": item.level,
            "risk_level_label": level_label(item.level),
            "risk_score": item.score,
            "risk_priority": LEVEL_PRIORITY.get(item.level, 4),
        }
        for index, item in enumerate(ordered)
    ]


def _default_actions() -> dict[str, list[str]]:
    return {
        "immediate": [
            "在田块四周设置隔离标记，限制人员与农机在发生区穿行。",
            "人工清除明显受害植株并带出田外集中处理，减少虫源。",
        ],
        "short_term": [
            "每 2 天巡查一次，拍照记录虫态与危害变化。",
            "采用粘虫板或诱捕器进行物理监测，记录诱集数量。",
        ],
        "escalation": [
            "虫口密度持续上升或危害范围扩大时，上报当地农技部门。",
        ],
    }


def _sources(
    entry: KnowledgeEntry | None,
    assessment: RiskAssessment,
    branch: str,
) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    if entry is not None:
        sources.extend(dict(item) for item in entry.sources)
    if assessment.trend_series:
        first = assessment.trend_series[0].get("date")
        last = assessment.trend_series[-1].get("date")
        sources.append(
            {
                "type": "history",
                "title": f"历史检测记录：近 {len(assessment.trend_series)} 次检测（{first} 至 {last}）",
            }
        )
    if branch == BRANCH_KB_MISSING:
        sources.append(
            {
                "type": "knowledge_base",
                "title": f"知识库未收录该害虫：{assessment.main.pest_name}，建议补充知识库",
            }
        )
    return sources


def build_advice(
    ctx: AdviceContext | Mapping[str, Any],
    assessment: RiskAssessment,
    kb: KnowledgeBase | None = None,
    role: str = "expert",
    work_order_id: str | None = None,
) -> dict[str, Any]:
    """生成包含固定字段、6 部分分区、分支与证据的处置建议卡。"""
    context = ctx if isinstance(ctx, AdviceContext) else AdviceContext.from_mapping(ctx)
    knowledge = kb or get_knowledge()
    main = assessment.main
    entry = knowledge.find(main.pest_name)
    branch = resolve_branch(assessment)
    base_actions = _default_actions()
    measures = {
        "immediate": entry.measure_items("immediate") if entry else base_actions["immediate"],
        "short_term": entry.measure_items("short_term") if entry else base_actions["short_term"],
        "escalation": entry.measure_items("escalation") if entry else base_actions["escalation"],
    }

    risk_items: list[str] = []
    immediate_actions: list[str] = list(measures["immediate"])
    short_term_actions: list[str] = list(measures["short_term"])
    escalation: list[str] = list(measures["escalation"])
    priority_list = _priority_list(assessment) if assessment.multi_pest else []

    if branch == BRANCH_KB_MISSING:
        risk_items.append(
            f"知识库未收录{main.pest_name}，当前按通用规则评估为{level_label(assessment.level)}"
            f"（风险分 {assessment.score}）"
        )
        immediate_actions = [
            "采集样本送检并上传清晰图片，确认害虫种类后再制定防治方案。",
            "对发生区域设置隔离标记，限制人员、农机和灌溉水跨区流动。",
            "人工清除明显受害植株并带出田外集中处理，减少虫源扩散。",
        ]
        short_term_actions = [
            "每 2 天巡查一次并拍照记录虫态变化与危害范围。",
            "在田块周边布设粘虫板或诱捕器进行物理监测，记录诱集数量。",
            "按 3-5 个样点采集标本，标注采样位置、时间与作物信息送检。",
        ]
        escalation = [
            "确认害虫种类或危害持续扩大时，立即上报当地农技部门请求鉴定与指导。",
            "周边田块出现类似症状时，扩大调查范围并同步送检。",
        ]
        risk_items.extend(main.reasons)
    elif branch == BRANCH_LOW_CONFIDENCE:
        risk_items.append(
            f"当前识别置信度较低（{main.confidence:.2f}），本建议仅作初步参考，需农技人员复核害虫种类"
        )
        risk_items.extend(main.reasons)
        immediate_actions = [
            "先由农技人员确认害虫种类，确认前保持田间现状。",
            "当前识别置信度较低，暂缓处置决策，等待复核结果。",
            "对疑似发生区域设置隔离标记，避免人员与农机交叉作业。",
        ]
        short_term_actions = [
            "每 2 天巡查一次并拍照记录虫态变化，形成可比对记录。",
            "在田块周边设置隔离带与粘虫板，开展物理监测。",
            "按 3-5 个样点采集样本送检，记录采样位置与时间。",
        ]
        escalation = [
            "农技人员复核确认害虫种类后，按确认结果重新生成处置建议。",
            "复核前虫情明显加重时，立即上报当地农技部门。",
        ]
    else:
        if branch == BRANCH_MULTI_PEST and priority_list:
            first = priority_list[0]
            risk_items.append(
                f"优先级 {first['priority']}：{first['pest_name']}，{first['risk_level_label']}"
            )
            for item in priority_list[1:]:
                risk_items.append(
                    f"优先级 {item['priority']}：{item['pest_name']}，{item['risk_level_label']}"
                    f"（风险分 {item['risk_score']}）"
                )
            short_term_actions.append(
                f"以{main.pest_name}为主进行处置，其余害虫每 3 天复查一次并记录数量变化。"
            )
        if branch == BRANCH_SUDDEN_RISE:
            risk_items.insert(0, _trend_phrase(assessment))
            immediate_actions.insert(0, _trend_phrase(assessment))
        risk_items.extend(main.reasons)

    # 去重同时保持顺序
    risk_items = list(dict.fromkeys(item for item in risk_items if item))
    immediate_actions = list(dict.fromkeys(item for item in immediate_actions if item))
    short_term_actions = list(dict.fromkeys(item for item in short_term_actions if item))
    escalation = list(dict.fromkeys(item for item in escalation if item))

    monitoring_plan = _monitoring_plan(assessment, entry)
    sources = _sources(entry, assessment, branch)

    monitoring_section = _section(
        SECTION_TITLES["monitoring_plan"],
        [
            f"首次复查：{monitoring_plan['recheck_after_hours']} 小时内完成",
            f"采样点数：{monitoring_plan['sample_points']} 个",
            f"当虫量超过 {monitoring_plan['upgrade_if_count_above']} 时升级处置",
        ],
        f"在{context.plot_id or '目标地块'}（{context.crop or assessment.crop}，"
        f"{context.growth_stage or assessment.growth_stage}）按计划复查。",
        **monitoring_plan,
        plot_id=context.plot_id or assessment.plot_id,
        crop=context.crop or assessment.crop,
        growth_stage=context.growth_stage or assessment.growth_stage,
    )

    sections: dict[str, dict[str, Any]] = {
        "risk_judgment": _section(
            SECTION_TITLES["risk_judgment"],
            risk_items,
            f"{main.pest_name} 当前判定为{level_label(assessment.level)}（风险分 {assessment.score}）。",
            pest_name=main.pest_name,
            risk_level=assessment.level,
            risk_score=assessment.score,
        ),
        "immediate_actions": _section(
            SECTION_TITLES["immediate_actions"],
            immediate_actions,
            "优先完成以下现场处置动作。",
        ),
        "short_term_actions": _section(
            SECTION_TITLES["short_term_actions"],
            short_term_actions,
            "在首次复查前持续执行短期措施。",
        ),
        "monitoring_plan": monitoring_section,
        "escalation": _section(
            SECTION_TITLES["escalation"],
            escalation,
            "出现以下情形时升级处置并上报。",
        ),
        "evidence_and_records": _section(
            SECTION_TITLES["evidence_and_records"],
            [
                f"知识库来源 {len(sources)} 条",
                f"关联工单：{work_order_id or '未创建'}",
                f"处置前照片 {len(context.photos_before)} 张，处置后照片 {len(context.photos_after)} 张",
            ],
            "建议内容、来源与现场照片均需留档备查。",
            sources=sources,
            work_order_id=work_order_id,
            photos_before=list(context.photos_before),
            photos_after=list(context.photos_after),
            feedback=dict(context.feedback) if context.feedback else None,
        ),
    }

    return {
        "detection_id": context.detection_id,
        "pest_name": main.pest_name,
        "count": main.count,
        "confidence": round(main.confidence, 4),
        "crop": context.crop or assessment.crop,
        "growth_stage": context.growth_stage or assessment.growth_stage,
        "plot_id": context.plot_id or assessment.plot_id,
        "risk_level": assessment.level,
        "risk_level_label": level_label(assessment.level),
        "risk_score": assessment.score,
        "risk_reasons": list(assessment.reasons),
        "immediate_actions": immediate_actions,
        "short_term_actions": short_term_actions,
        "monitoring_plan": monitoring_plan,
        "escalation": escalation,
        "sources": sources,
        "disclaimer": DISCLAIMER,
        "sections": sections,
        "branch": branch,
        "priority_list": priority_list,
        "factor_breakdown": main.factor_breakdown.to_dict(),
        "trend_series": [dict(item) for item in assessment.trend_series],
        "work_order_id": work_order_id,
        "role": role,
    }


def project_for_role(advice: Mapping[str, Any], role: str) -> dict[str, Any]:
    """按角色投影建议卡，控制可见分区与细节深度。"""
    view_role = ROLE_VIEW_MAP.get(str(role or "user").lower(), "farmer")
    advice_sections = advice.get("sections") or {}
    allowed = VISIBLE_SECTIONS[view_role]
    sections = {name: dict(advice_sections[name]) for name in allowed if name in advice_sections}

    if view_role == "farmer":
        judgement = sections.get("risk_judgment") or {}
        sections["risk_judgment"] = {
            "title": judgement.get("title", SECTION_TITLES["risk_judgment"]),
            "items": [],
            "summary": judgement.get("summary", ""),
            "pest_name": advice.get("pest_name"),
            "risk_level": advice.get("risk_level"),
            "risk_score": advice.get("risk_score"),
        }
    elif view_role == "operator":
        judgement = sections.get("risk_judgment") or {}
        judgement.update(
            {
                "pest_name": advice.get("pest_name"),
                "count": advice.get("count"),
                "confidence": advice.get("confidence"),
                "risk_level": advice.get("risk_level"),
                "risk_score": advice.get("risk_score"),
                "reasons": advice.get("risk_reasons", []),
            }
        )
        sections["risk_judgment"] = judgement

    projection: dict[str, Any] = {
        "role": view_role,
        "source_role": role,
        "detail_level": DETAIL_LEVELS[view_role],
        "sections": sections,
        "visible_sections": list(allowed),
        "branch": advice.get("branch"),
        "disclaimer": advice.get("disclaimer", DISCLAIMER),
    }

    if view_role == "farmer":
        projection["immediate_actions"] = advice.get("immediate_actions", [])
        projection["monitoring_plan"] = advice.get("monitoring_plan", {})
        projection["escalation"] = advice.get("escalation", [])
    elif view_role == "operator":
        plan = advice.get("monitoring_plan", {})
        projection["field_tasks"] = {
            "plot_id": advice.get("plot_id", ""),
            "sample_points": plan.get("sample_points", 5),
            "recheck_after_hours": plan.get("recheck_after_hours", 48),
            "photo_requirements": [
                "处置前拍摄地块全景与受害植株近景",
                "处置后在同角度拍摄对比照片",
                "照片需包含时间水印并上传工单",
            ],
        }
    else:
        projection["factor_breakdown"] = advice.get("factor_breakdown", {})
        projection["trend_series"] = advice.get("trend_series", [])
        projection["sources"] = advice.get("sources", [])
        projection["priority_list"] = advice.get("priority_list", [])
        projection["work_order_id"] = advice.get("work_order_id")

    if view_role == "admin":
        projection["admin_notes"] = [
            "区域风险汇总入口：GET /api/risk/region-summary?days=7",
            "如 7 天内同地块同害虫重复预警，需核查前期处置效果。",
            "资源调度提示：按风险等级与工单优先级统筹分配操作员与农技专家。",
        ]

    return projection
