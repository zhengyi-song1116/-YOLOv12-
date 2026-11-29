"""统计接口 Schema。"""
from pydantic import BaseModel


class ClassCount(BaseModel):
    name: str
    count: int


class StatsOverview(BaseModel):
    user_count: int
    detection_count: int
    history_count: int
    audit_count: int
    class_distribution: list[ClassCount]
