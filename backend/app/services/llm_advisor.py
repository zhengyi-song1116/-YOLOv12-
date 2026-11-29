"""DeepSeek 知识增强建议服务。

LLM 只负责在规则引擎生成的建议卡之上补充 ``expert_notes``；
未配置 Key、超时、返回格式错误等任何异常都会降级为模板说明，绝不抛出。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Mapping

from app.domain.knowledge import KnowledgeEntry

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_TIMEOUT = 20.0
MAX_NOTES_LENGTH = 500

SYSTEM_PROMPT = (
    "你是农业植保知识助手。只能引用给定知识库内容与风险信息，"
    "不得新增农药名称或剂量，不得编造来源。"
    "请只返回 JSON：{\"expert_notes\": \"不超过500字的中文补充说明\"}。"
)

_ENV_LOADED = False


def _load_env_files() -> None:
    """尝试加载 backend/.env、backend/.env.development 与仓库根 .env。"""
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    try:
        from dotenv import load_dotenv
    except Exception:  # pragma: no cover - python-dotenv 为项目已有依赖
        return
    backend_dir = Path(__file__).resolve().parents[2]
    candidates = (
        backend_dir / ".env",
        backend_dir.parent / ".env",
        backend_dir / ".env.development",
    )
    for candidate in candidates:
        try:
            if candidate.is_file():
                load_dotenv(candidate, override=False)
        except Exception:  # pragma: no cover - 环境文件损坏时保持静默
            continue


def _resolve_api_key(api_key: str | None) -> str:
    if api_key:
        return api_key.strip()
    _load_env_files()
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    try:
        from app.core.config import get_settings

        return (get_settings().deepseek_api_key or "").strip()
    except Exception:  # pragma: no cover - 配置模块不可用时回退环境变量
        return ""


def _truncate(text: str, limit: int = MAX_NOTES_LENGTH) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _sanitize(text: str, secret: str | None) -> str:
    if secret and secret in text:
        return text.replace(secret, "***")
    return text


class LLMAdvisor:
    """DeepSeek 建议增强适配器（惰性导入 openai，失败即降级）。"""

    def __init__(
        self,
        client: Any | None = None,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        timeout: float = DEFAULT_TIMEOUT,
        base_url: str = DEFAULT_BASE_URL,
    ) -> None:
        self._client = client
        self._api_key = _resolve_api_key(api_key)
        self.model = model
        self.timeout = timeout
        self.base_url = base_url

    @property
    def key_present(self) -> bool:
        """是否已配置 DeepSeek API Key。"""
        return bool(self._api_key)

    def key_fingerprint(self) -> str:
        """返回脱敏的 Key 指纹，禁止输出完整密钥。"""
        if not self._api_key:
            return "未配置"
        return f"len={len(self._api_key)},prefix={self._api_key[:3]}***"

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        from openai import OpenAI  # 惰性导入，避免无 Key 场景依赖

        self._client = OpenAI(
            api_key=self._api_key,
            base_url=self.base_url,
            timeout=self.timeout,
        )
        return self._client

    def _build_prompt(self, advice: Mapping[str, Any], entry: KnowledgeEntry | None) -> str:
        trend = advice.get("trend_series") or []
        trend_text = "、".join(f"{item.get('date')}:{item.get('count')}" for item in trend) or "无历史记录"
        kb_text = entry.summary() if entry is not None else "知识库未收录该害虫，只能给出通用监测与送检建议。"
        return (
            f"作物：{advice.get('crop')}；生育期：{advice.get('growth_stage')}；"
            f"地块：{advice.get('plot_id')}\n"
            f"害虫：{advice.get('pest_name')}；数量：{advice.get('count')}；"
            f"置信度：{advice.get('confidence')}\n"
            f"风险等级：{advice.get('risk_level')}；风险分：{advice.get('risk_score')}\n"
            f"风险原因：{'；'.join(advice.get('risk_reasons') or [])}\n"
            f"历史趋势（日期:数量）：{trend_text}\n"
            f"知识库条目：\n{kb_text}\n"
            "请基于以上信息补充专家说明，只能引用上述知识库内容，不得新增农药名称或剂量，"
            "不得编造来源，输出 JSON：{\"expert_notes\": \"...\"}。"
        )

    def _parse_notes(self, content: str) -> str:
        text = (content or "").strip()
        if text.startswith("```"):
            text = text[3:]
            if text.lstrip().lower().startswith("json"):
                text = text.lstrip()[4:]
            if text.rstrip().endswith("```"):
                text = text.rstrip()[:-3]
            text = text.strip()
        try:
            payload = json.loads(text)
        except (TypeError, ValueError) as exc:
            raise ValueError("LLM 返回内容不是合法 JSON") from exc
        if not isinstance(payload, Mapping):
            raise ValueError("LLM 返回的 JSON 结构不正确")
        notes = str(payload.get("expert_notes") or payload.get("notes") or "").strip()
        if not notes:
            raise ValueError("LLM 返回内容缺少 expert_notes")
        return _truncate(notes)

    def template_notes(self, advice: Mapping[str, Any], entry: KnowledgeEntry | None) -> str:
        """基于知识库字段拼接模板化专家说明（降级路径）。"""
        parts: list[str] = [
            f"{advice.get('pest_name')}当前风险等级为{advice.get('risk_level')}"
            f"（风险分 {advice.get('risk_score')}），作物 {advice.get('crop')}，"
            f"生育期 {advice.get('growth_stage')}。"
        ]
        if entry is not None:
            parts.append(f"危害症状：{entry.symptoms}")
            incidence = entry.high_incidence or {}
            if incidence.get("description"):
                parts.append(f"高发条件：{incidence.get('description')}")
            immediate = entry.measure_items("immediate")
            if immediate:
                parts.append(f"立即处置：{immediate[0]}")
            if entry.cautions:
                parts.append(f"注意事项：{entry.cautions[0]}")
        else:
            parts.append("知识库未收录该害虫，请先采集样本送检并上传清晰图片，确认种类后再制定防治方案。")
        parts.append("具体防治措施应遵循当地植保部门和农药标签要求。")
        return _truncate("".join(parts))

    def enrich(self, advice: dict[str, Any], entry: KnowledgeEntry | None) -> dict[str, Any]:
        """调用 DeepSeek 补充专家说明；任何失败都返回模板内容。"""
        fallback_notes = self.template_notes(advice, entry)
        if not self.key_present:
            return {
                "status": "fallback_no_key",
                "expert_notes": fallback_notes,
                "provider": "template",
                "error": None,
                "model": self.model,
            }

        started = time.perf_counter()
        try:
            prompt = self._build_prompt(advice, entry)
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=600,
                timeout=self.timeout,
            )
            content = response.choices[0].message.content or ""
            notes = self._parse_notes(content)
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            usage = getattr(response, "usage", None)
            usage_payload: dict[str, Any] | None = None
            if usage is not None:
                try:
                    usage_payload = {
                        "prompt_tokens": getattr(usage, "prompt_tokens", None),
                        "completion_tokens": getattr(usage, "completion_tokens", None),
                        "total_tokens": getattr(usage, "total_tokens", None),
                    }
                except Exception:  # pragma: no cover - usage 缺失不影响主流程
                    usage_payload = None
            if not notes:
                return {
                    "status": "fallback_error",
                    "expert_notes": fallback_notes,
                    "provider": "template",
                    "error": "LLM 返回内容为空",
                    "model": self.model,
                    "latency_ms": latency_ms,
                    "usage": usage_payload,
                }
            return {
                "status": "llm",
                "expert_notes": notes,
                "provider": "deepseek",
                "error": None,
                "model": self.model,
                "latency_ms": latency_ms,
                "usage": usage_payload,
            }
        except Exception as exc:  # noqa: BLE001 - 降级路径必须吞掉所有异常
            return {
                "status": "fallback_error",
                "expert_notes": fallback_notes,
                "provider": "template",
                "error": _sanitize(str(exc), self._api_key),
                "model": self.model,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            }


def default_advisor() -> LLMAdvisor:
    """返回默认 LLM 适配器实例。"""
    return LLMAdvisor()
