"""模型运行配置。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String

from app.models.base import Base


class ModelConfig(Base):
    __tablename__ = "model_config"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(128), nullable=False, default="YOLOv12-Pest")
    model_path = Column(String(512), nullable=False)
    img_size = Column(Integer, default=640)
    conf_thresh = Column(Float, default=0.5)
    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
