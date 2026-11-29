"""模型配置 Schema。"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ModelConfigRead(BaseModel):
    id: Optional[int] = None
    model_name: str = "YOLOv12-Pest"
    model_path: str
    img_size: int = 640
    conf_thresh: float = 0.5
    updated_by: Optional[int] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ModelConfigUpdate(BaseModel):
    model_name: str = "YOLOv12-Pest"
    model_path: str = Field(min_length=1)
    img_size: int = Field(default=640, ge=320, le=2048)
    conf_thresh: float = Field(default=0.5, ge=0.05, le=1.0)
