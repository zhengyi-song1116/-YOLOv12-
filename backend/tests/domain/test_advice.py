"""处置建议卡与角色投影测试。"""
from __future__ import annotations

import pytest

from app.domain.advice import (
    BRANCH_KB_MISSING,
    BRANCH_LOW_CONFIDENCE,
    BRANCH_MULTI_PEST,
    BRANCH_STANDARD,
    BRANCH_SUDDEN_RISE,
    DISCLAIMER,
    AdviceContext,
    build_advice,
    project_for_role,
)
from app.domain.knowledge import KnowledgeBase, get_knowledge
from app.domain.risk import assess

USER_FIELDS = [
    "detection_id",
    "pest_name",
    "crop",
    "growth_stage",
    "risk_level",
    "risk_score",
    "risk_reasons",
    "immediate_actions",
    "short_term_actions",
    "monitoring_plan",
    "escalation",
    "sources",
    "disclaimer",
]
SECTION_KEYS = [
    "risk_judgment",
    "immediate_actions",
    "short_term_actions",
    "monitoring_plan",
    "escalation",
    "evidence_and_records",
]
BANNED_DRUG_WORDS = ("药剂", "用药", "施药", "农药", "化学防治")


def _advice(items, *, history=None, crop="水稻", growth_stage="分蘖期", temperature=None, humidity=None, role="expert"):
    kb = get_knowledge()
    assessment = assess(
        items,
        crop=crop,
        growth_stage=growth_stage,
        plot_id="A-03",
        history=history,
        temperature=temperature,
        humidity=humidity,
        kb=kb,
    )
    context = AdviceContext(
        detection_id="9",
        plot_id="A-03",
        crop=crop,
        growth_stage=growth_stage,
        history=tuple(assessment.trend_series),
        temperature=temperature,
        humidity=humidity,
        photos_before=("/before.jpg",),
        feedback={"note": "已复核"},
    )
    return build_advice(context, assessment, kb=kb, role=role, work_order_id="WO-1")


def test_standard_advice_has_all_required_fields_and_sections():
    advice = _advice([{"pest_name": "稻飞虱", "count": 5, "confidence": 0.9}])
    assert advice["branch"] == BRANCH_STANDARD
    for field in USER_FIELDS:
        assert field in advice
    assert list(advice["sections"].keys()) == SECTION_KEYS
    for section in advice["sections"].values():
        assert section["title"]
        assert isinstance(section["items"], list)
        assert section["summary"]
    assert advice["disclaimer"] == DISCLAIMER == "具体防治措施应遵循当地植保部门和农药标签要求。"
    assert advice["risk_level"] == "medium"
    assert advice["risk_score"] == 33
    assert advice["monitoring_plan"]["recheck_after_hours"] == 48
    assert advice["monitoring_plan"]["sample_points"] == 5
    assert advice["monitoring_plan"]["upgrade_if_count_above"] == 80
    evidence = advice["sections"]["evidence_and_records"]
    assert evidence["work_order_id"] == "WO-1"
    assert evidence["photos_before"] == ["/before.jpg"]
    assert evidence["photos_after"] == []
    assert evidence["feedback"] == {"note": "已复核"}
    assert advice["sources"]
    assert advice["work_order_id"] == "WO-1"


def test_low_confidence_branch_forbids_drug_advice():
    advice = _advice([{"pest_name": "稻飞虱", "count": 10, "confidence": 0.3}])
    assert advice["branch"] == BRANCH_LOW_CONFIDENCE
    assert advice["immediate_actions"][0].startswith("先由农技人员确认害虫种类")
    assert "置信度较低" in "".join(advice["immediate_actions"])
    for word in BANNED_DRUG_WORDS:
        assert word not in "".join(advice["immediate_actions"])
        assert word not in "".join(advice["short_term_actions"])
    assert all("确认" in item or "采样" in item or "巡查" in item or "隔离" in item for item in advice["short_term_actions"])


def test_kb_missing_branch_samples_and_forbids_drug_advice():
    advice = _advice([{"pest_name": "神秘害虫", "count": 8, "confidence": 0.9}])
    assert advice["branch"] == BRANCH_KB_MISSING
    assert "采集样本送检并上传清晰图片" in advice["immediate_actions"][0]
    assert any("知识库未收录该害虫" in item["title"] for item in advice["sources"])
    for word in BANNED_DRUG_WORDS:
        assert word not in "".join(advice["immediate_actions"])
        assert word not in "".join(advice["short_term_actions"])


def test_multi_pest_priority_list_order():
    advice = _advice(
        [
            {"pest_name": "玉米螟", "count": 5, "confidence": 0.9},
            {"pest_name": "稻飞虱", "count": 46, "confidence": 0.92},
        ]
    )
    assert advice["branch"] == BRANCH_MULTI_PEST
    priorities = advice["priority_list"]
    assert [item["priority"] for item in priorities] == [1, 2]
    assert priorities[0]["pest_name"] == "稻飞虱"
    assert priorities[0]["risk_score"] >= priorities[1]["risk_score"]
    assert advice["sections"]["risk_judgment"]["items"][0].startswith("优先级 1：稻飞虱")


def test_sudden_rise_branch_writes_trend_phrase():
    history = [
        {"date": "2026-11-22", "count": 12},
        {"date": "2026-11-24", "count": 18},
        {"date": "2026-11-26", "count": 31},
    ]
    advice = _advice([{"pest_name": "稻飞虱", "count": 20, "confidence": 0.92}], history=history)
    assert advice["branch"] == BRANCH_SUDDEN_RISE
    phrase = "近 3 次检测数量分别为 12、18、31，呈持续上升趋势"
    assert phrase in "".join(advice["sections"]["risk_judgment"]["items"])
    assert phrase in "".join(advice["immediate_actions"])


def test_branch_priority_rules():
    history = [
        {"date": "2026-11-22", "count": 12},
        {"date": "2026-11-24", "count": 18},
        {"date": "2026-11-26", "count": 31},
    ]
    # kb_missing 优先于 low_confidence 与 multi_pest
    missing = _advice(
        [
            {"pest_name": "神秘害虫", "count": 20, "confidence": 0.2},
            {"pest_name": "稻飞虱", "count": 30, "confidence": 0.9},
        ],
        history=history,
    )
    assert missing["branch"] == BRANCH_KB_MISSING
    # low_confidence 优先于 multi_pest/sudden_rise
    low = _advice(
        [
            {"pest_name": "稻飞虱", "count": 60, "confidence": 0.2},
            {"pest_name": "玉米螟", "count": 3, "confidence": 0.9},
        ],
        history=history,
    )
    assert low["branch"] == BRANCH_LOW_CONFIDENCE


def test_recheck_hours_follow_risk_level():
    low = _advice([{"pest_name": "稻飞虱", "count": 4, "confidence": 0.9}], growth_stage="成熟期")
    severe = _advice(
        [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
        history=[
            {"date": "2026-11-22", "count": 12},
            {"date": "2026-11-24", "count": 18},
            {"date": "2026-11-26", "count": 31},
        ],
        temperature=28.0,
        humidity=85.0,
    )
    assert low["risk_level"] == "low"
    assert low["monitoring_plan"]["recheck_after_hours"] == 72
    assert severe["risk_level"] == "severe"
    assert severe["monitoring_plan"]["recheck_after_hours"] == 12


@pytest.mark.parametrize(
    "role,expected,detail",
    [
        ("user", ["risk_judgment", "immediate_actions", "monitoring_plan", "escalation"], "brief"),
        (
            "operator",
            [
                "risk_judgment",
                "immediate_actions",
                "short_term_actions",
                "monitoring_plan",
                "evidence_and_records",
            ],
            "field",
        ),
        ("expert", SECTION_KEYS, "full"),
        ("admin", SECTION_KEYS, "full"),
    ],
)
def test_role_projection_visible_sections(role, expected, detail):
    advice = _advice([{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}])
    view = project_for_role(advice, role)
    assert view["visible_sections"] == expected
    assert view["detail_level"] == detail
    assert list(view["sections"].keys()) == expected
    if role == "user":
        assert view["role"] == "farmer"
        judgement = view["sections"]["risk_judgment"]
        assert judgement["pest_name"] == "稻飞虱"
        assert "risk_level" in judgement and "risk_score" in judgement
        assert "factor_breakdown" not in view
        assert "sources" not in view
    elif role == "operator":
        assert view["field_tasks"]["plot_id"] == "A-03"
        assert view["field_tasks"]["sample_points"] >= 1
        assert view["field_tasks"]["photo_requirements"]
        assert "factor_breakdown" not in view
    elif role == "expert":
        assert view["factor_breakdown"]["raw_score"] > 0
        assert view["trend_series"] == advice["trend_series"]
        assert view["sources"]
    elif role == "admin":
        assert view["admin_notes"]
        assert any("region-summary" in note for note in view["admin_notes"])


def test_farmer_judgement_hides_factor_details():
    advice = _advice([{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}])
    view = project_for_role(advice, "farmer")
    assert view["role"] == "farmer"
    assert view["sections"]["risk_judgment"]["items"] == []


def test_kb_without_monitoring_uses_defaults():
    payload = {
        "version": "test",
        "pests": [
            {
                "id": "demo",
                "name": "演示害虫",
                "display_name": "演示害虫",
                "aliases": [],
                "crops": ["水稻"],
                "hazard_weight": 1.0,
                "risk_thresholds": {"default": 10},
                "stage_risk": {"分蘖期": 1.0},
                "measures": {
                    "immediate": ["a", "b"],
                    "short_term": ["c", "d"],
                    "escalation": ["e", "f"],
                },
                "cautions": ["注意安全"],
                "sources": [{"type": "knowledge_base", "title": "t"}],
            }
        ],
    }
    kb = KnowledgeBase.from_dict(payload)
    assessment = assess(
        [{"pest_name": "演示害虫", "count": 5, "confidence": 0.9}],
        crop="水稻",
        growth_stage="分蘖期",
        kb=kb,
    )
    advice = build_advice(AdviceContext(plot_id="B-01", crop="水稻", growth_stage="分蘖期"), assessment, kb=kb)
    assert advice["monitoring_plan"]["sample_points"] == 5
    assert advice["monitoring_plan"]["upgrade_if_count_above"] >= 30
    assert advice["sections"]["evidence_and_records"]["work_order_id"] is None
