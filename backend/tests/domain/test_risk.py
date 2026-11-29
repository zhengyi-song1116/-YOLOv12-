"""风险评分领域测试。"""
from __future__ import annotations

from datetime import date

import pytest

from app.domain.knowledge import KnowledgeBase, get_knowledge
from app.domain.risk import (
    LEVEL_HIGH,
    LEVEL_LOW,
    LEVEL_MEDIUM,
    LEVEL_SEVERE,
    RiskInputError,
    assess,
    assess_pest,
    clamp,
    normalize_history,
)

TODAY = date(2026, 11, 29)
HISTORY = [
    {"date": "2026-11-22", "count": 12},
    {"date": "2026-11-24", "count": 18},
    {"date": "2026-11-26", "count": 31},
]


def test_exact_formula_and_reasons():
    kb = get_knowledge()
    result = assess_pest(
        "稻飞虱",
        46,
        0.92,
        crop="水稻",
        growth_stage="分蘖期",
        history=HISTORY,
        temperature=28.0,
        humidity=85.0,
        kb=kb,
        today=TODAY,
    )
    # 40*1 + 25*1 + 15*1 + 10*1 + 10*0.8 = 98
    assert result.score == 98
    assert result.level == LEVEL_SEVERE
    breakdown = result.factor_breakdown
    assert breakdown.threshold == pytest.approx(22)
    assert breakdown.density_ratio == pytest.approx(46 / 22)
    assert breakdown.density_score == pytest.approx(1.0)
    assert breakdown.trend_rate == pytest.approx((31 - 12) / 12)
    assert breakdown.trend_score == pytest.approx(1.0)
    assert breakdown.stage_score == pytest.approx(1.0)
    assert breakdown.env_score == pytest.approx(1.0)
    assert breakdown.hazard_score == pytest.approx(0.8)
    assert breakdown.raw_score == pytest.approx(98.0)
    assert breakdown.confidence_factor == pytest.approx(1.0)
    assert breakdown.contributions["density"] == pytest.approx(40.0)

    reasons = "；".join(result.reasons)
    assert "检测数量为 46，超过知识库阈值 22 的 2.1 倍" in reasons
    assert "近 7 天数量增长 158%" in reasons
    assert "近 3 次检测数量分别为 12、18、31，呈持续上升趋势" in reasons
    assert "当前处于分蘖期" in reasons
    assert "处于高发区间" in reasons
    assert result.sudden_rise is True
    assert result.consecutive_rise is True


def test_zero_count_is_no_risk():
    result = assess_pest("稻飞虱", 0, 0.92, crop="水稻", growth_stage="分蘖期", kb=get_knowledge())
    assert result.score == 0
    assert result.level == LEVEL_LOW
    assert result.reasons == ("检测数量为 0，未检出稻飞虱，判定为无风险",)


def test_level_boundaries():
    kb = get_knowledge()
    low = assess_pest(
        "稻飞虱", 4, 0.9, crop="水稻", growth_stage="成熟期", kb=kb
    )
    medium = assess_pest(
        "稻飞虱", 20, 0.9, crop="水稻", growth_stage="分蘖期", kb=kb
    )
    high = assess_pest(
        "稻飞虱", 30, 0.9, crop="水稻", growth_stage="分蘖期", kb=kb
    )
    severe = assess_pest(
        "稻飞虱",
        46,
        0.92,
        crop="水稻",
        growth_stage="分蘖期",
        history=HISTORY,
        temperature=28.0,
        humidity=85.0,
        kb=kb,
    )
    assert low.level == LEVEL_LOW
    assert medium.level == LEVEL_MEDIUM
    assert high.level == LEVEL_HIGH
    assert severe.level == LEVEL_SEVERE
    assert low.score < medium.score < high.score < severe.score


def test_confidence_is_clamped_and_factor_bands():
    kb = get_knowledge()
    high_conf = assess_pest("稻飞虱", 30, 1.8, crop="水稻", growth_stage="分蘖期", kb=kb)
    assert high_conf.confidence == pytest.approx(1.0)
    assert high_conf.factor_breakdown.confidence_factor == pytest.approx(1.0)

    mid_conf = assess_pest("稻飞虱", 30, 0.6, crop="水稻", growth_stage="分蘖期", kb=kb)
    assert mid_conf.factor_breakdown.confidence_factor == pytest.approx(0.9)

    low_conf = assess_pest("稻飞虱", 30, -0.5, crop="水稻", growth_stage="分蘖期", kb=kb)
    assert low_conf.confidence == pytest.approx(0.0)
    assert low_conf.factor_breakdown.confidence_factor == pytest.approx(0.75)


def test_count_negative_raises():
    with pytest.raises(ValueError):
        assess_pest("稻飞虱", -1, 0.9, crop="水稻", growth_stage="分蘖期", kb=get_knowledge())
    with pytest.raises(RiskInputError):
        assess(
            [{"pest_name": "稻飞虱", "count": -3, "confidence": 0.9}],
            crop="水稻",
            growth_stage="分蘖期",
            kb=get_knowledge(),
        )


def test_empty_items_and_missing_context_raise():
    kb = get_knowledge()
    with pytest.raises(ValueError):
        assess([], crop="水稻", growth_stage="分蘖期", kb=kb)
    with pytest.raises(ValueError):
        assess([{"pest_name": "稻飞虱", "count": 1, "confidence": 0.9}], crop="", growth_stage="分蘖期", kb=kb)
    with pytest.raises(ValueError):
        assess([{"pest_name": "稻飞虱", "count": 1, "confidence": 0.9}], crop="水稻", growth_stage="", kb=kb)
    with pytest.raises(ValueError):
        assess_pest("", 1, 0.9, crop="水稻", growth_stage="分蘖期", kb=kb)


def test_history_sorted_and_future_ignored():
    kb = get_knowledge()
    unordered = [
        {"date": "2026-11-26", "count": 31},
        {"date": "2030-01-01", "count": 999},
        {"date": "2026-11-22", "count": 12},
        {"date": "2026-11-24", "count": 18},
    ]
    result = assess_pest(
        "稻飞虱", 30, 0.9, crop="水稻", growth_stage="分蘖期", history=unordered, kb=kb, today=TODAY
    )
    assert [point["date"] for point in result.trend_series] == [
        "2026-11-22",
        "2026-11-24",
        "2026-11-26",
    ]
    assert result.trend_rate == pytest.approx((31 - 12) / 12)


def test_history_negative_raises():
    with pytest.raises(ValueError):
        normalize_history([{"date": "2026-11-22", "count": -1}], today=TODAY)


def test_missing_knowledge_uses_defaults():
    kb = get_knowledge()
    result = assess_pest(
        "未知害虫X", 3, 0.9, crop="水稻", growth_stage="分蘖期", kb=kb
    )
    assert result.kb_matched is False
    assert result.entry_id is None
    assert result.threshold == 1.0
    assert result.factor_breakdown.hazard_weight == 0.8
    assert "知识库未收录" in "；".join(result.reasons)


def test_multi_pest_uses_highest_score():
    kb = get_knowledge()
    result = assess(
        [
            {"pest_name": "玉米螟", "count": 5, "confidence": 0.9},
            {"pest_name": "稻飞虱", "count": 46, "confidence": 0.92},
        ],
        crop="水稻",
        growth_stage="分蘖期",
        kb=kb,
    )
    assert result.multi_pest is True
    assert result.main.pest_name == "稻飞虱"
    assert result.level == result.items[0].level
    assert result.score == max(item.score for item in result.items)
    assert "同时检出 2 种害虫" in "；".join(result.reasons)


def test_env_score_rules():
    kb = get_knowledge()
    planthopper = kb.find("稻飞虱")
    from app.domain.risk import _env_score

    assert _env_score(planthopper, None, None) == pytest.approx(0.5)
    assert _env_score(planthopper, 28.0, 85.0) == pytest.approx(1.0)
    assert _env_score(planthopper, 10.0, 85.0) == pytest.approx(0.5)
    assert _env_score(planthopper, 10.0, 10.0) == pytest.approx(0.0)
    assert _env_score(None, 28.0, 85.0) == pytest.approx(0.5)


def test_clamp():
    assert clamp(-1) == 0
    assert clamp(0.4) == pytest.approx(0.4)
    assert clamp(3) == 1


def test_threshold_non_positive_handled():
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
                "risk_thresholds": {"default": 0},
                "stage_risk": {"分蘖期": 1.2},
                "measures": {"immediate": [], "short_term": [], "escalation": []},
                "cautions": [],
                "sources": [],
            }
        ],
    }
    kb = KnowledgeBase.from_dict(payload)
    result = assess_pest("演示害虫", 2, 0.9, crop="水稻", growth_stage="分蘖期", kb=kb)
    assert result.threshold == 1.0
    assert result.factor_breakdown.density_ratio == pytest.approx(2.0)
