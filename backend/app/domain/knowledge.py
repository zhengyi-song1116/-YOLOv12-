"""害虫知识库领域模型。

本模块为纯标准库实现：只依赖 ``dataclasses`` / ``json`` / ``pathlib``，
不导入 FastAPI、SQLAlchemy、openai、redis 等框架依赖，便于单元测试与复用。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

DEFAULT_KB_PATH = Path(__file__).resolve().parents[2] / "data" / "pest_knowledge.json"


def normalize_name(value: str) -> str:
    """归一化名称：忽略大小写、空格、下划线与连字符。"""
    if value is None:
        return ""
    return "".join(ch for ch in str(value).strip().lower() if ch not in " _-")


@dataclass
class KnowledgeEntry:
    """单条害虫知识库条目。"""

    id: str
    name: str
    display_name: str
    aliases: tuple[str, ...] = ()
    crops: tuple[str, ...] = ()
    hazard_weight: float = 0.8
    symptoms: str = ""
    high_incidence: dict[str, Any] = field(default_factory=dict)
    risk_thresholds: dict[str, float] = field(default_factory=dict)
    stage_risk: dict[str, float] = field(default_factory=dict)
    measures: dict[str, Any] = field(default_factory=dict)
    cautions: tuple[str, ...] = ()
    sources: tuple[dict[str, Any], ...] = ()
    model_labels: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "KnowledgeEntry":
        """由 JSON 字典构造条目，缺失字段使用安全默认值。"""
        return cls(
            id=str(payload.get("id") or ""),
            name=str(payload.get("name") or payload.get("display_name") or ""),
            display_name=str(payload.get("display_name") or payload.get("name") or ""),
            aliases=tuple(str(item) for item in payload.get("aliases") or ()),
            crops=tuple(str(item) for item in payload.get("crops") or ()),
            hazard_weight=float(payload.get("hazard_weight") or 0.8),
            symptoms=str(payload.get("symptoms") or ""),
            high_incidence=dict(payload.get("high_incidence") or {}),
            risk_thresholds={
                str(key): float(value)
                for key, value in (payload.get("risk_thresholds") or {}).items()
            },
            stage_risk={
                str(key): float(value)
                for key, value in (payload.get("stage_risk") or {}).items()
            },
            measures=dict(payload.get("measures") or {}),
            cautions=tuple(str(item) for item in payload.get("cautions") or ()),
            sources=tuple(
                dict(item) for item in payload.get("sources") or () if isinstance(item, dict)
            ),
            model_labels=tuple(str(item) for item in payload.get("model_labels") or ()),
        )

    def matches(self, query: str) -> bool:
        """判断查询名称（中文名、显示名、别名、模型标签）是否命中本条。"""
        key = normalize_name(query)
        if not key:
            return False
        candidates = (self.id, self.name, self.display_name, *self.aliases, *self.model_labels)
        return any(normalize_name(item) == key for item in candidates)

    def threshold_for(self, crop: str | None = None) -> float:
        """返回指定作物的风险阈值；缺失或非正数时回退到默认值/1。"""
        raw: float | None = None
        if crop and crop in self.risk_thresholds:
            raw = self.risk_thresholds[crop]
        if raw is None:
            raw = self.risk_thresholds.get("default")
        try:
            value = float(raw) if raw is not None else 1.0
        except (TypeError, ValueError):
            value = 1.0
        return value if value > 0 else 1.0

    def stage_factor(self, growth_stage: str | None) -> float:
        """返回生育期风险系数，未配置的生育期按 1.0 处理。"""
        if not growth_stage:
            return 1.0
        try:
            return float(self.stage_risk.get(growth_stage, 1.0))
        except (TypeError, ValueError):
            return 1.0

    @property
    def monitoring(self) -> dict[str, Any]:
        """返回知识库中的复查监测配置。"""
        measures = self.measures or {}
        plan = measures.get("monitoring") or {}
        return dict(plan) if isinstance(plan, dict) else {}

    def measure_items(self, key: str) -> list[str]:
        """返回指定处置措施类别的文本列表。"""
        value = (self.measures or {}).get(key) or []
        if isinstance(value, str):
            return [value]
        return [str(item) for item in value if str(item).strip()]

    def summary(self, max_length: int = 600) -> str:
        """生成用于 LLM 提示词的知识库条目摘要。"""
        incidence = self.high_incidence or {}
        temp = incidence.get("temp") or []
        humidity = incidence.get("humidity") or []
        parts = [
            f"害虫：{self.display_name}（{self.name}）",
            f"危害症状：{self.symptoms}",
            f"高发条件：{incidence.get('description', '')}",
            f"适宜温度：{temp if temp else '未给出'}；适宜湿度：{humidity if humidity else '未给出'}",
            f"防治阈值：{self.risk_thresholds}",
            f"立即处置：{'；'.join(self.measure_items('immediate'))}",
            f"短期措施：{'；'.join(self.measure_items('short_term'))}",
            f"升级条件：{'；'.join(self.measure_items('escalation'))}",
            f"注意事项：{'；'.join(self.cautions)}",
        ]
        text = "\n".join(part for part in parts if part.strip())
        return text[:max_length]

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "aliases": list(self.aliases),
            "crops": list(self.crops),
            "hazard_weight": self.hazard_weight,
            "symptoms": self.symptoms,
            "high_incidence": dict(self.high_incidence),
            "risk_thresholds": dict(self.risk_thresholds),
            "stage_risk": dict(self.stage_risk),
            "measures": dict(self.measures),
            "cautions": list(self.cautions),
            "sources": [dict(item) for item in self.sources],
            "model_labels": list(self.model_labels),
        }


@dataclass
class KnowledgeBase:
    """害虫知识库集合，提供名称检索与阈值查询。"""

    entries: tuple[KnowledgeEntry, ...]
    version: str = "1.0.0"
    updated_at: str = ""
    _index: dict[str, KnowledgeEntry] = field(init=False, repr=False, default_factory=dict)

    def __post_init__(self) -> None:
        index: dict[str, KnowledgeEntry] = {}
        for entry in self.entries:
            keys = (entry.id, entry.name, entry.display_name, *entry.aliases, *entry.model_labels)
            for key in keys:
                normalized = normalize_name(key)
                if normalized and normalized not in index:
                    index[normalized] = entry
        self._index = index

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "KnowledgeBase":
        """由 JSON 字典构造知识库。"""
        entries = tuple(
            KnowledgeEntry.from_dict(item) for item in payload.get("pests") or () if isinstance(item, dict)
        )
        return cls(
            entries=entries,
            version=str(payload.get("version") or "1.0.0"),
            updated_at=str(payload.get("updated_at") or ""),
        )

    def find(self, query: str | None) -> KnowledgeEntry | None:
        """按中文名/英文别名/id 查找条目，忽略大小写、空格与下划线。"""
        key = normalize_name(query or "")
        if not key:
            return None
        return self._index.get(key)

    def find_by_id(self, entry_id: str | None) -> KnowledgeEntry | None:
        """按知识库 id 查找条目。"""
        key = normalize_name(entry_id or "")
        if not key:
            return None
        return self._index.get(key)

    def list(self, crop: str | None = None, q: str | None = None) -> list[KnowledgeEntry]:
        """按作物与关键字过滤知识库条目。"""
        results: list[KnowledgeEntry] = []
        query = (q or "").strip().lower()
        for entry in self.entries:
            if crop and crop not in entry.crops:
                continue
            if query:
                haystack = " ".join(
                    (
                        entry.id,
                        entry.name,
                        entry.display_name,
                        *entry.aliases,
                        *entry.model_labels,
                        entry.symptoms,
                    )
                ).lower()
                if query not in haystack:
                    continue
            results.append(entry)
        return results

    def threshold_for(self, pest_name: str, crop: str | None = None) -> float:
        """返回指定害虫与作物的阈值，未收录时返回 1。"""
        entry = self.find(pest_name)
        if entry is None:
            return 1.0
        return entry.threshold_for(crop)

    def model_label_coverage(self, labels: Iterable[str]) -> dict[str, str | None]:
        """返回模型标签到知识库条目 id 的映射，未收录为 None。"""
        coverage: dict[str, str | None] = {}
        for label in labels:
            entry = self.find(label)
            coverage[label] = entry.id if entry else None
        return coverage


@lru_cache(maxsize=8)
def _load_from_path(path_str: str) -> KnowledgeBase:
    path = Path(path_str)
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return KnowledgeBase.from_dict(payload)


def load_knowledge(path: str | Path | None = None) -> KnowledgeBase:
    """加载知识库文件；默认读取 ``backend/data/pest_knowledge.json``。"""
    target = Path(path) if path is not None else DEFAULT_KB_PATH
    return _load_from_path(str(target.resolve()))


_DEFAULT_KB: KnowledgeBase | None = None


def get_knowledge() -> KnowledgeBase:
    """返回进程内默认知识库单例。"""
    global _DEFAULT_KB
    if _DEFAULT_KB is None:
        _DEFAULT_KB = load_knowledge()
    return _DEFAULT_KB


def clear_knowledge_cache() -> None:
    """清空知识库缓存（主要供测试使用）。"""
    global _DEFAULT_KB
    _DEFAULT_KB = None
    _load_from_path.cache_clear()
