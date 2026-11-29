from pydantic_settings import BaseSettings
from functools import lru_cache
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


# 显式加载 backend/.env，保证 os.getenv() 能读到 .env 中的变量
_BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(_BACKEND_DIR / ".env", override=False)

class Settings(BaseSettings):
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
        f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@localhost:5432/{POSTGRES_DB}"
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
    
    class Config:
        env_file = ".env"
        case_sensitive = True  # 区分大小写的变量名

@lru_cache()
def get_settings():
    return Settings()
