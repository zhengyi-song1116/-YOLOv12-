"""DeepSeek 真实调用冒烟脚本。

读取仓库根 ``.env`` / ``backend/.env`` 中的 DEEPSEEK_API_KEY，
真实调用一次 ``deepseek-chat``，把脱敏后的请求与返回写入
``evidence/llm/deepseek-live.json``。脚本本身不打印、不落盘任何完整密钥。

用法（在 backend 目录）：
    python scripts/llm_live_smoke.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_DIR = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.domain.advice import AdviceContext, build_advice  # noqa: E402
from app.domain.knowledge import get_knowledge  # noqa: E402
from app.domain.risk import assess  # noqa: E402
from app.services.llm_advisor import LLMAdvisor  # noqa: E402

EVIDENCE_PATH = _REPO_DIR / "evidence" / "llm" / "deepseek-live.json"


def build_sample() -> tuple[dict, object, object]:
    """构造一个真实业务场景：稻飞虱分蘖期、近 3 次持续上升。"""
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
    context = AdviceContext(
        detection_id=None,
        plot_id="A-03",
        crop="水稻",
        growth_stage="分蘖期",
        history=tuple(assessment.trend_series),
        temperature=28.0,
        humidity=85.0,
    )
    advice = build_advice(context, assessment, kb=kb, role="expert")
    entry = kb.find(assessment.main.pest_name)
    return advice, entry, kb


def main() -> int:
    advice, entry, _kb = build_sample()
    advisor = LLMAdvisor()
    result = advisor.enrich(advice, entry)
    existing: dict = {}
    if EVIDENCE_PATH.is_file():
        try:
            existing = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = {}

    payload = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "kind": "llm_advisor_live",
        "base_url": advisor.base_url,
        "model": advisor.model,
        "timeout_seconds": advisor.timeout,
        "key_present": advisor.key_present,
        "key_fingerprint": advisor.key_fingerprint(),
        "scenario": {
            "plot_id": advice.get("plot_id"),
            "crop": advice.get("crop"),
            "growth_stage": advice.get("growth_stage"),
            "pest_name": advice.get("pest_name"),
            "count": advice.get("count"),
            "confidence": advice.get("confidence"),
            "risk_level": advice.get("risk_level"),
            "risk_score": advice.get("risk_score"),
            "branch": advice.get("branch"),
            "trend_series": advice.get("trend_series"),
        },
        "status": result.get("status"),
        "provider": result.get("provider"),
        "latency_ms": result.get("latency_ms"),
        "expert_notes": result.get("expert_notes"),
        "expert_notes_length": len(result.get("expert_notes") or ""),
        "error": result.get("error"),
        "usage": result.get("usage"),
        "previous_connectivity_probe": existing.get("connectivity", existing)
        if isinstance(existing, dict)
        else None,
    }
    # previous_connectivity_probe 若等于自身会产生递归，去掉重复结构
    if payload["previous_connectivity_probe"] == existing:
        payload["previous_connectivity_probe"] = {
            key: existing.get(key)
            for key in ("generated_at", "model", "status", "latency_ms", "response_text")
            if isinstance(existing, dict) and key in existing
        }

    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "status": payload["status"],
                "provider": payload["provider"],
                "latency_ms": payload["latency_ms"],
                "expert_notes_length": payload["expert_notes_length"],
                "key_fingerprint": payload["key_fingerprint"],
                "evidence": str(EVIDENCE_PATH),
            },
            ensure_ascii=False,
        )
    )
    return 0 if payload["status"] == "llm" else 1


if __name__ == "__main__":
    raise SystemExit(main())
