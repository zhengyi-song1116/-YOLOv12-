"""真实 DeepSeek 调用测试（opt-in）。"""
from __future__ import annotations

import os

import pytest

from app.domain.advice import AdviceContext, build_advice
from app.domain.knowledge import get_knowledge
from app.domain.risk import assess
from app.services.llm_advisor import LLMAdvisor

live = pytest.mark.skipif(
    os.getenv("YOLOPEST_LIVE_LLM") != "1",
    reason="仅当 YOLOPEST_LIVE_LLM=1 时运行真实 DeepSeek 调用",
)


@live
@pytest.mark.live
def test_deepseek_live_enrich_returns_notes():
    kb = get_knowledge()
    assessment = assess(
        [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
        crop="水稻",
        growth_stage="分蘖期",
        plot_id="A-03",
        history=[
            {"date": "2026-11-22", "count": 12},
            {"date": "2026-11-24", "count": 18},
            {"date": "2026-11-26", "count": 31},
        ],
        temperature=28.0,
        humidity=85.0,
        kb=kb,
    )
    advice = build_advice(
        AdviceContext(
            plot_id="A-03",
            crop="水稻",
            growth_stage="分蘖期",
            history=tuple(assessment.trend_series),
            temperature=28.0,
            humidity=85.0,
        ),
        assessment,
        kb=kb,
    )
    advisor = LLMAdvisor()
    assert advisor.key_present, "未配置 DEEPSEEK_API_KEY，无法运行 live 测试"
    result = advisor.enrich(advice, kb.find("稻飞虱"))
    assert result["status"] == "llm", result
    assert result["provider"] == "deepseek"
    assert result["expert_notes"]
    assert "sk-" not in (result["error"] or "")
