"""配置加载回归测试（D1：CWD 无关、额外键忽略、连接串取实际 .env）。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from dotenv import dotenv_values

from app.core.config import ENV_FILES, Settings, _apply_env_files, get_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
ROOT_ENV = REPO_ROOT / ".env"
ENV_VALUES = dotenv_values(ROOT_ENV)

CONFIG_PROBE = (
    "import json, os;"
    "from app.core.config import Settings, get_settings;"
    "s = get_settings();"
    "print(json.dumps({"
    "'redis_url': s.redis_url,"
    "'database_url': s.DATABASE_URL,"
    "'cwd': os.getcwd(),"
    "'extra': Settings.model_config.get('extra')"
    "}))"
)

_RESET_KEYS = (
    "REDIS_URL",
    "DATABASE_URL",
    "DEEPSEEK_API_KEY",
    "MODEL_PATH",
    "IMG_SIZE",
    "CONF_THRESH",
    "DEBUG",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
    "SECRET_KEY",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "CORS_ORIGINS",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_MODEL",
)


def _run_config_probe(cwd: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """在指定 CWD 的独立进程中加载配置，避免模块缓存影响。"""
    env = os.environ.copy()
    for key in _RESET_KEYS:
        env.pop(key, None)
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-c", CONFIG_PROBE],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.parametrize("cwd", [BACKEND_DIR, REPO_ROOT], ids=["cwd-backend", "cwd-repo-root"])
def test_env_loaded_regardless_of_cwd(cwd):
    proc = _run_config_probe(cwd)
    assert proc.returncode == 0, proc.stderr[-2000:]
    payload = json.loads(proc.stdout.strip().splitlines()[-1])
    assert Path(payload["cwd"]).resolve() == cwd.resolve()
    assert payload["extra"] == "ignore"
    redis_ok = payload["redis_url"] == ENV_VALUES.get("REDIS_URL")
    database_ok = payload["database_url"] == ENV_VALUES.get("DATABASE_URL")
    assert redis_ok, "Redis URL 未从 .env 加载"
    assert database_ok, "DATABASE_URL 未从 .env 加载"
    assert urlsplit(payload["redis_url"]).hostname == "192.168.42.26"


def test_repo_root_env_with_extra_keys_does_not_raise():
    # 仓库根 .env 含 VITE_* 等额外键；旧实现会抛 extra_forbidden
    proc = _run_config_probe(REPO_ROOT)
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert "extra_forbidden" not in proc.stderr
    assert Settings.model_config.get("extra") == "ignore"


def test_extra_keys_in_explicit_env_file_are_ignored(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "VITE_API_URL=http://localhost:3000\nVITE_UNKNOWN=value\nREDIS_URL=redis://ignored:6379/0\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=str(env_file))
    assert settings.redis_url


def test_redis_and_database_url_match_dotenv():
    settings = get_settings()
    expected_redis = os.environ.get("REDIS_URL") or ENV_VALUES.get("REDIS_URL")
    expected_database = os.environ.get("DATABASE_URL") or ENV_VALUES.get("DATABASE_URL")
    assert (settings.redis_url == expected_redis) is True, "redis_url 与 .env 不一致"
    assert (settings.DATABASE_URL == expected_database) is True, "DATABASE_URL 与 .env 不一致"
    assert urlsplit(settings.redis_url).hostname == "192.168.42.26"
    assert urlsplit(settings.DATABASE_URL).hostname == "localhost"


def test_backend_env_overrides_root_env(tmp_path, monkeypatch):
    root_env = tmp_path / "root.env"
    backend_env = tmp_path / "backend.env"
    root_env.write_text("REDIS_URL=redis://root:6379/0\nONLY_ROOT=x\nVITE_EXTRA=y\n", encoding="utf-8")
    backend_env.write_text("REDIS_URL=redis://backend:6379/0\n", encoding="utf-8")
    monkeypatch.delenv("REDIS_URL", raising=False)
    added = ["ONLY_ROOT", "VITE_EXTRA"]
    try:
        loaded = _apply_env_files((root_env, backend_env))
        assert loaded == (str(root_env), str(backend_env))
        assert os.environ["REDIS_URL"] == "redis://backend:6379/0"
        assert os.environ["ONLY_ROOT"] == "x"
    finally:
        for key in added:
            os.environ.pop(key, None)


def test_process_environment_has_highest_priority(tmp_path, monkeypatch):
    root_env = tmp_path / "root.env"
    backend_env = tmp_path / "backend.env"
    root_env.write_text("REDIS_URL=redis://root:6379/0\n", encoding="utf-8")
    backend_env.write_text("REDIS_URL=redis://backend:6379/0\n", encoding="utf-8")
    monkeypatch.setenv("REDIS_URL", "redis://os-env:6379/9")
    _apply_env_files((root_env, backend_env))
    assert os.environ["REDIS_URL"] == "redis://os-env:6379/9"


def test_env_file_priority_order():
    assert ENV_FILES[0].name == ".env"
    assert ENV_FILES[1] == BACKEND_DIR / ".env"
    assert ENV_FILES[0].parent == REPO_ROOT
