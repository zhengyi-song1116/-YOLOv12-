"""M1 环境基线探针（仅用于生成证据，不进入运行时）。

读取仓库根目录 .env，实测：Python 三方库版本、PostgreSQL 连接与 schema 创建/删除、
Redis ping、外网可达性。所有输出不含密钥；结果写入 evidence/env/env-probe.json。
"""
from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENV_PATH = REPO / ".env"
OUT = Path(__file__).resolve().parent / "env-probe.json"


def load_env(path: Path) -> dict[str, str]:
    """解析 .env（不依赖第三方库，不打印值）。"""
    data: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def redact_url(url: str) -> str:
    """隐藏 URL 中的口令，用于证据记录。"""
    if "@" not in url:
        return url
    scheme, _, rest = url.partition("://")
    _, _, hostpart = rest.partition("@")
    userinfo = rest.split("@", 1)[0]
    user = userinfo.split(":", 1)[0]
    return f"{scheme}://{user}:***@{hostpart}"


def lib_versions() -> dict[str, str]:
    """采集关键三方库版本。"""
    import fastapi
    import httpx
    import openai
    import pydantic
    import redis as redis_lib
    import sqlalchemy
    import torch

    versions = {
        "python": __import__("sys").version.split()[0],
        "fastapi": fastapi.__version__,
        "pydantic": pydantic.VERSION,
        "sqlalchemy": sqlalchemy.__version__,
        "openai": openai.__version__,
        "redis": redis_lib.__version__,
        "httpx": httpx.__version__,
        "torch": torch.__version__,
    }
    try:
        import asyncpg

        versions["asyncpg"] = asyncpg.__version__
    except Exception as exc:  # pragma: no cover - 证据脚本
        versions["asyncpg"] = f"unavailable: {exc}"
    try:
        import cv2

        versions["opencv"] = cv2.__version__
    except Exception as exc:  # pragma: no cover
        versions["opencv"] = f"unavailable: {exc}"
    return versions


async def probe_postgres(database_url: str) -> dict:
    """连接 PostgreSQL：读版本、建 schema/表、删 schema，全程计时。"""
    import asyncpg

    dsn = database_url.replace("postgresql+asyncpg://", "postgresql://")
    schema = f"m1_probe_{uuid.uuid4().hex[:8]}"
    started = time.perf_counter()
    conn = await asyncpg.connect(dsn)
    result: dict = {
        "connected": True,
        "connect_ms": round((time.perf_counter() - started) * 1000, 1),
        "dsn": redact_url(dsn.split("?")[0]),
        "schema": schema,
    }
    try:
        result["server_version"] = await conn.fetchval("SHOW server_version")
        result["database"] = await conn.fetchval("SELECT current_database()")
        result["current_user"] = await conn.fetchval("SELECT current_user")
        result["public_users_table_count"] = await conn.fetchval(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = 'users'"
        )
        if result["public_users_table_count"]:
            result["public_users_row_count"] = await conn.fetchval("SELECT count(*) FROM public.users")
        t0 = time.perf_counter()
        await conn.execute(f'CREATE SCHEMA "{schema}"')
        await conn.execute(
            f'CREATE TABLE "{schema}".probe (id serial PRIMARY KEY, note text)'
        )
        await conn.execute(f'INSERT INTO "{schema}".probe (note) VALUES ($1)', "m1")
        tables = await conn.fetch(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = $1",
            schema,
        )
        result["schema_tables"] = [row["table_name"] for row in tables]
        await conn.execute(f'DROP SCHEMA "{schema}" CASCADE')
        result["schema_create_drop_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        result["schema_exists_after_drop"] = await conn.fetchval(
            "SELECT count(*) FROM information_schema.schemata WHERE schema_name = $1",
            schema,
        )
    finally:
        await conn.close()
    result["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return result


def probe_redis(redis_url: str) -> dict:
    """Redis ping 与版本采集，计时。"""
    import redis as redis_lib

    started = time.perf_counter()
    client = redis_lib.Redis.from_url(redis_url, socket_connect_timeout=5, socket_timeout=5)
    try:
        pong = client.ping()
        info = client.info("server")
        return {
            "ping": bool(pong),
            "server_version": info.get("redis_version"),
            "mode": info.get("redis_mode"),
            "os": info.get("os"),
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "url": redact_url(redis_url),
        }
    finally:
        client.close()


def probe_network() -> dict:
    """HTTP 探测 pypi 与 npm registry。"""
    import httpx

    out = {}
    for name, url in (
        ("pypi", "https://pypi.org/simple/"),
        ("npm", "https://registry.npmjs.org/"),
        ("deepseek_host", "https://api.deepseek.com"),
    ):
        t0 = time.perf_counter()
        try:
            resp = httpx.get(url, timeout=10, follow_redirects=True)
            out[name] = {
                "status_code": resp.status_code,
                "ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        except Exception as exc:
            out[name] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def main() -> None:
    """执行全部探针并落盘 JSON。"""
    env = load_env(ENV_PATH)
    record: dict = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "repo": str(REPO),
        "env_file": str(ENV_PATH),
        "env_keys": sorted(env.keys()),
        "versions": lib_versions(),
        "network": probe_network(),
    }
    try:
        record["postgres"] = asyncio.run(probe_postgres(env["DATABASE_URL"]))
    except Exception as exc:
        record["postgres"] = {"connected": False, "error": f"{type(exc).__name__}: {exc}"}
    try:
        record["redis"] = probe_redis(env["REDIS_URL"])
    except Exception as exc:
        record["redis"] = {"ping": False, "error": f"{type(exc).__name__}: {exc}"}
    record["deepseek_key_present"] = bool(os.environ.get("DEEPSEEK_API_KEY") or env.get("DEEPSEEK_API_KEY"))

    OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    print(f"\nwritten: {OUT}")


if __name__ == "__main__":
    main()
