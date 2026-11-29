"""DeepSeek 适配器降级与解析测试（不产生网络调用）。"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.domain.advice import AdviceContext, build_advice
from app.domain.knowledge import get_knowledge
from app.domain.risk import assess
from app.services.llm_advisor import DEFAULT_BASE_URL, LLMAdvisor


class FakeCompletions:
    def __init__(self, response=None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response


def make_client(response=None, error=None) -> SimpleNamespace:
    completions = FakeCompletions(response=response, error=error)
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def make_response(content: str):
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150)
    return SimpleNamespace(choices=[choice], usage=usage)


def _advice_and_entry():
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
        kb=kb,
    )
    advice = build_advice(
        AdviceContext(plot_id="A-03", crop="水稻", growth_stage="分蘖期", history=tuple(assessment.trend_series)),
        assessment,
        kb=kb,
    )
    return advice, kb.find("稻飞虱")


def test_no_key_returns_template_without_network():
    advisor = LLMAdvisor(api_key=" ")
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert result["status"] == "fallback_no_key"
    assert result["provider"] == "template"
    assert result["error"] is None
    assert "稻飞虱" in result["expert_notes"]
    assert "具体防治措施应遵循当地植保部门和农药标签要求" in result["expert_notes"]
    assert advisor.key_present is False


def test_fake_client_json_response_is_parsed():
    client = make_client(make_response('{"expert_notes": "优先排水晒田并加密复查。"}'))
    advisor = LLMAdvisor(client=client, api_key="sk-test-key")
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert result["status"] == "llm"
    assert result["provider"] == "deepseek"
    assert result["expert_notes"] == "优先排水晒田并加密复查。"
    assert result["error"] is None
    assert result["usage"]["total_tokens"] == 150
    call = client.chat.completions.calls[0]
    assert call["model"] == "deepseek-chat"
    assert call["temperature"] == pytest.approx(0.2)
    assert call["max_tokens"] == 600
    assert call["timeout"] == pytest.approx(20.0)
    assert "知识库" in call["messages"][1]["content"]
    assert "不得新增农药名称或剂量" in call["messages"][1]["content"]


def test_code_fenced_json_is_parsed():
    client = make_client(make_response('```json\n{"expert_notes": "加强监测。"}\n```'))
    advisor = LLMAdvisor(client=client, api_key="sk-test-key")
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert result["status"] == "llm"
    assert result["expert_notes"] == "加强监测。"


def test_invalid_json_falls_back_with_template():
    client = make_client(make_response("这不是 JSON"))
    advisor = LLMAdvisor(client=client, api_key="sk-test-key")
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert result["status"] == "fallback_error"
    assert result["provider"] == "template"
    assert result["error"]
    assert "稻飞虱" in result["expert_notes"]


def test_exception_falls_back_and_does_not_raise():
    client = make_client(error=TimeoutError("请求超时"))
    advisor = LLMAdvisor(client=client, api_key="sk-test-key")
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert result["status"] == "fallback_error"
    assert "请求超时" in result["error"]
    assert result["expert_notes"]


def test_error_message_masks_api_key():
    secret = "sk-very-secret-key"
    client = make_client(error=RuntimeError(f"auth failed for {secret}"))
    advisor = LLMAdvisor(client=client, api_key=secret)
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert secret not in result["error"]
    assert "***" in result["error"]


def test_key_fingerprint_is_masked():
    advisor = LLMAdvisor(client=make_client(), api_key="sk-abcdef123456")
    fingerprint = advisor.key_fingerprint()
    assert "sk-abcdef123456" not in fingerprint
    assert fingerprint.startswith("len=")


def test_default_base_url_constant():
    advisor = LLMAdvisor(api_key="sk-x")
    assert advisor.base_url == DEFAULT_BASE_URL == "https://api.deepseek.com"


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{}",
        '{"notes": ""}',
        '{"other": "value"}',
        "[1, 2, 3]",
    ],
)
def test_unusable_llm_content_falls_back(content):
    client = make_client(make_response(content))
    advisor = LLMAdvisor(client=client, api_key="sk-test-key")
    advice, entry = _advice_and_entry()
    result = advisor.enrich(advice, entry)
    assert result["status"] == "fallback_error"
    assert result["expert_notes"]
