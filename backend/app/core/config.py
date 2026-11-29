"""应用配置。

配置来源优先级（高 → 低）：
1. 进程环境变量（部署/测试显式注入）；
2. `backend/.env`；
3. 仓库根 `.env`。

`.env` 文件按绝对路径加载，与进程 CWD 无关；未知键只写入环境变量，
不会触发 pydantic-settings 的 ``extra_forbidden``。
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Sequence

from dotenv import dotenv_values
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_DIR.parent

# 低优先级在前、高优先级在后：仓库根 .env → backend/.env
ENV_FILES: tuple[Path, ...] = (_REPO_ROOT / ".env", _BACKEND_DIR / ".env")


def _apply_env_files(paths: Sequence[Path]) -> tuple[str, ...]:
    """按低→高优先级合并 .env 文件，并只补齐尚未存在的环境变量。"""
    merged: dict[str, str] = {}
    loaded: list[str] = []
    for path in paths:
        candidate = Path(path)
        if not candidate.is_file():
            continue
        loaded.append(str(candidate))
        for key, value in dotenv_values(candidate).items():
            if value is not None:
                merged[key] = value
    for key, value in merged.items():
        os.environ.setdefault(key, value)
    return tuple(loaded)


LOADED_ENV_FILES = _apply_env_files(ENV_FILES)


class Settings(BaseSettings):
    """应用配置（字段默认值在模块导入时从已加载的环境变量求值）。"""

    model_config = SettingsConfigDict(
        env_file=None,
        extra="ignore",
        case_sensitive=True,
    )

    # 现有配置
    debug: bool = os.getenv("DEBUG", "False").lower() == "true"
    model_path: str = os.getenv("MODEL_PATH", "./model_weights/best.pt")
    img_size: int = int(os.getenv("IMG_SIZE", "640"))
    conf_thresh: float = float(os.getenv("CONF_THRESH", "0.5"))

    # CORS 与 DeepSeek
    cors_origins: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000",
    )
    deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    deepseek_base_url: str = os.getenv(
        "DEEPSEEK_BASE_URL",
        "https://api.deepseek.com/v1",
    )
    deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    # 数据库配置 - 使用明确的默认值
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "yolopest")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "yolopest")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "yolopest")
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@localhost:5432/{POSTGRES_DB}",
    )

    # Redis配置
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # 为了向后兼容，保留小写版本
    @property
    def database_url(self) -> str:
        return self.DATABASE_URL

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    # FastAPI Users配置
    secret_key: str = os.getenv("SECRET_KEY", "YOUR_SECRET_KEY_CHANGE_THIS_IN_PRODUCTION")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


@lru_cache()
def get_settings():
    return Settings()
