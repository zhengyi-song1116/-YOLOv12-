"""DeepSeek 最小连通性调用（M1 基线证据，不输出 Key）。

读取仓库根 .env 的 DEEPSEEK_API_KEY，调用 https://api.deepseek.com 的 deepseek-chat，
记录延迟、模型返回与 token 用量，结果写入 evidence/llm/deepseek-live.json。
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENV_PATH = REPO / ".env"
OUT = Path(__file__).resolve().parent / "deepseek-live.json"


def load_env(path: Path) -> dict[str, str]:
    """解析 .env，返回键值对（不打印敏感值）。"""
    data: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def main() -> None:
    """执行一次最小 chat.completions 调用并落盘脱敏结果。"""
    env = load_env(ENV_PATH)
    api_key = env.get("DEEPSEEK_API_KEY", "")
    record: dict = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "key_present": bool(api_key),
        "key_fingerprint": f"len={len(api_key)},prefix={api_key[:3]}***",  # 仅长度与前缀，非完整 Key
    }
    if not api_key:
        record["status"] = "skipped_no_key"
        OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return

    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com", timeout=20.0, max_retries=1)
    started = time.perf_counter()
    try:
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": "请只回复两个字：收到"}],
            temperature=0.0,
            max_tokens=16,
        )
        latency = round((time.perf_counter() - started) * 1000, 1)
        record.update(
            {
                "status": "ok",
                "latency_ms": latency,
                "response_text": (resp.choices[0].message.content or "").strip(),
                "finish_reason": resp.choices[0].finish_reason,
                "usage": resp.usage.model_dump() if resp.usage else None,
                "response_model": resp.model,
            }
        )
    except Exception as exc:
        record.update(
            {
                "status": "error",
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                "error": f"{type(exc).__name__}: {exc}",
            }
        )
    OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    print(f"\nwritten: {OUT}")


if __name__ == "__main__":
    main()
