"""打印脱敏后的配置加载结果，用于 CWD 无关性证据。"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from app.core.config import LOADED_ENV_FILES, Settings, get_settings

settings = get_settings()
redis_url = urlsplit(settings.redis_url)
database_url = urlsplit(settings.DATABASE_URL)
print(
    json.dumps(
        {
            "cwd": os.getcwd(),
            "loaded_files": [Path(path).name for path in LOADED_ENV_FILES],
            "redis": {
                "host": redis_url.hostname,
                "port": redis_url.port,
                "db": (redis_url.path or "").lstrip("/"),
            },
            "database": {
                "host": database_url.hostname,
                "port": database_url.port,
                "db": (database_url.path or "").lstrip("/"),
            },
            "extra": Settings.model_config.get("extra"),
            "model_path": settings.model_path,
            "img_size": settings.img_size,
            "conf_thresh": settings.conf_thresh,
        },
        ensure_ascii=False,
    )
)
