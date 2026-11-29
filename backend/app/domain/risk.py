"""虫情风险评分领域逻辑。

确定性、可解释的四级风险评估：所有因子与权重均按设计契约 §4.2 实现，
纯标准库实现，不依赖框架。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Iterable, Mapping, Sequence

from app.domain.knowledge import KnowledgeBase, KnowledgeEntry, get_knowledge

LEVEL_LOW = "low"
LEVEL_MEDIUM = "medium"
LEVEL_HIGH = "high"
LEVEL_SEVERE = "severe"

LEVEL_ORDER = (LEVEL_LOW, LEVEL_MEDIUM, LEVEL_HIGH, LEVEL_SEVERE)
LEVEL_LABELS = {
    LEVEL_LOW: "低风险",
    LEVEL_MEDIUM: "中风险",
    LEVEL_HIGH: "高风险",
    LEVEL_SEVERE: "严重",
}
LEVEL_PRIORITY = {
    LEVEL_SEVERE: 1,
    LEVEL_HIGH: 2,
    LEVEL_MEDIUM: 3,
    LEVEL_LOW: 4,
}

WEIGHT_DENSITY = 0.40
WEIGHT_TREND = 0.25
WEIGHT_STAGE = 0.15
WEIGHT_ENV = 0.10
WEIGHT_HAZARD = 0.10

DEFAULT_HAZARD_WEIGHT = 0.8
DEFAULT_THRESHOLD = 1.0


class RiskInputError(ValueError):
    """风险评估输入非法。"""


def level_label(level: str) -> str:
    """返回风险等级的中文名称。"""
    return LEVEL_LABELS.get(level, level)


def priority_for_level(level: str) -> int:
    """风险等级转换为工单优先级（1 最高，4 最低）。"""
    return LEVEL_PRIORITY.get(level, 4)


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """把数值截断到闭区间 [low, high]。"""
    if value < low:
        return low
    if value > high:
        return high
    return value


def _to_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def normalize_history(
    history: Iterable[Mapping[str, Any]] | None,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """规范化历史检测记录：按日期升序、忽略未来日期、校验数量。"""
    if not history:
        return []
    current = today or date.today()
    rows: list[tuple[date, int]] = []
    for item in history:
        if not isinstance(item, Mapping):
            continue
        point = _to_date(item.get("date"))
        if point is None or point > current:
            continue
        try:
            count = int(item.get("count") or 0)
        except (TypeError, ValueError) as exc:
            raise RiskInputError("历史检测数量必须为整数") from exc
        if count < 0:
            raise RiskInputError("历史检测数量不能为负数")
        rows.append((point, count))
    rows.sort(key=lambda row: row[0])
    return [{"date": point.isoformat(), "count": count} for point, count in rows]


def _trend(series: Sequence[Mapping[str, Any]]) -> tuple[float, bool]:
    """计算趋势增长率与是否连续 3 次上升。"""
    if len(series) < 2:
        return 0.0, False
    first = float(series[0].get("count") or 0)
    last = float(series[-1].get("count") or 0)
    trend_rate = (last - first) / max(first, 1.0)
    consecutive = False
    if len(series) >= 3:
        tail = [float(item.get("count") or 0) for item in series[-3:]]
        consecutive = tail[0] < tail[1] < tail[2]
    return trend_rate, consecutive


def _env_score(
    entry: KnowledgeEntry | None,
    temperature: float | None,
    humidity: float | None,
) -> float:
    """计算温湿度与高发区间的匹配度。"""
    if entry is None or (temperature is None and humidity is None):
        return 0.5
    incidence = entry.high_incidence or {}
    matched = 0
    provided = 0
    temp_range = incidence.get("temp") or []
    humidity_range = incidence.get("humidity") or []
    if temperature is not None and len(temp_range) == 2:
        provided += 1
        if float(temp_range[0]) <= float(temperature) <= float(temp_range[1]):
            matched += 1
    if humidity is not None and len(humidity_range) == 2:
        provided += 1
        if float(humidity_range[0]) <= float(humidity) <= float(humidity_range[1]):
            matched += 1
    if provided == 0:
        return 0.5
    return matched / provided


def _confidence_factor(confidence: float) -> float:
    if confidence >= 0.7:
        return 1.0
    if confidence >= 0.5:
        return 0.9
    return 0.75


@dataclass
class FactorBreakdown:
    """单个害虫的风险因子拆解，供专家角色展示。"""

    threshold: float
    density_ratio: float
    density_score: float
    trend_rate: float
    trend_score: float
    stage_factor: float
    stage_score: float
    env_score: float
    hazard_weight: float
    hazard_score: float
    raw_score: float
    confidence_factor: float
    contributions: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "threshold": round(self.threshold, 4),
            "density_ratio": round(self.density_ratio, 4),
            "density_score": round(self.density_score, 4),
            "trend_rate": round(self.trend_rate, 4),
            "trend_score": round(self.trend_score, 4),
            "stage_factor": round(self.stage_factor, 4),
            "stage_score": round(self.stage_score, 4),
            "env_score": round(self.env_score, 4),
            "hazard_weight": round(self.hazard_weight, 4),
            "hazard_score": round(self.hazard_score, 4),
            "raw_score": round(self.raw_score, 4),
            "confidence_factor": round(self.confidence_factor, 4),
            "contributions": {key: round(value, 4) for key, value in self.contributions.items()},
        }


@dataclass
class PestAssessment:
    """单个害虫的评估结果。"""

    pest_name: str
    count: int
    confidence: float
    score: int
    level: str
    reasons: tuple[str, ...]
    factor_breakdown: FactorBreakdown
    threshold: float
    kb_matched: bool
    entry_id: str | None
    matched_name: str | None
    trend_series: tuple[dict[str, Any], ...] = ()
    trend_rate: float = 0.0
    stage_factor: float = 1.0
    sudden_rise: bool = False
    consecutive_rise: bool = False

    @property
    def level_label(self) -> str:
        """风险等级中文名称。"""
        return level_label(self.level)

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "pest_name": self.pest_name,
            "count": self.count,
            "confidence": round(self.confidence, 4),
            "score": self.score,
            "level": self.level,
            "level_label": self.level_label,
            "reasons": list(self.reasons),
            "factor_breakdown": self.factor_breakdown.to_dict(),
            "threshold": round(self.threshold, 4),
            "kb_matched": self.kb_matched,
            "entry_id": self.entry_id,
            "matched_name": self.matched_name,
            "trend_series": [dict(item) for item in self.trend_series],
            "trend_rate": round(self.trend_rate, 4),
            "stage_factor": round(self.stage_factor, 4),
            "sudden_rise": self.sudden_rise,
            "consecutive_rise": self.consecutive_rise,
        }


@dataclass
class RiskAssessment:
    """一次风险评估（可含多种害虫）的结果。"""

    items: tuple[PestAssessment, ...]
    level: str
    score: int
    crop: str
    growth_stage: str
    plot_id: str = ""
    reasons: tuple[str, ...] = ()
    trend_series: tuple[dict[str, Any], ...] = ()
    kb_matched: bool = True
    kb_missing: bool = False
    low_confidence: bool = False
    multi_pest: bool = False
    sudden_rise: bool = False
    temperature: float | None = None
    humidity: float | None = None

    @property
    def main(self) -> PestAssessment:
        """返回主害虫（风险分最高）评估结果。"""
        return self.items[0]

    @property
    def level_label(self) -> str:
        """整体风险等级中文名称。"""
        return level_label(self.level)

    @property
    def priority(self) -> int:
        """整体风险对应的工单优先级。"""
        return priority_for_level(self.level)

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "plot_id": self.plot_id,
            "crop": self.crop,
            "growth_stage": self.growth_stage,
            "level": self.level,
            "level_label": self.level_label,
            "score": self.score,
            "priority": self.priority,
            "reasons": list(self.reasons),
            "trend_series": [dict(item) for item in self.trend_series],
            "kb_matched": self.kb_matched,
            "kb_missing": self.kb_missing,
            "low_confidence": self.low_confidence,
            "multi_pest": self.multi_pest,
            "sudden_rise": self.sudden_rise,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "items": [item.to_dict() for item in self.items],
        }


def _build_reasons(
    *,
    pest_name: str,
    count: int,
    confidence: float,
    threshold: float,
    density_ratio: float,
    kb_matched: bool,
    matched_name: str | None,
    trend_series: Sequence[Mapping[str, Any]],
    trend_rate: float,
    consecutive_rise: bool,
    stage_factor: float,
    growth_stage: str,
    env_score: float,
    entry: KnowledgeEntry | None,
    temperature: float | None,
    humidity: float | None,
) -> list[str]:
    """生成包含可核对数字的中文风险原因。"""
    if count <= 0:
        return [f"检测数量为 0，未检出{pest_name}，判定为无风险"]

    reasons: list[str] = []
    if kb_matched:
        if density_ratio >= 1.0:
            reasons.append(
                f"检测数量为 {count}，超过知识库阈值 {threshold:g} 的 {density_ratio:.1f} 倍"
            )
        else:
            reasons.append(
                f"检测数量为 {count}，为知识库阈值 {threshold:g} 的 {density_ratio:.1f} 倍"
            )
    else:
        reasons.append(
            f"知识库未收录{pest_name}，按默认阈值 {threshold:g} 评估，检测数量为 {count}"
        )

    if len(trend_series) >= 2:
        percent = int(round(trend_rate * 100))
        if percent > 0:
            reasons.append(f"近 7 天数量增长 {percent}%")
        elif percent < 0:
            reasons.append(f"近 7 天数量下降 {abs(percent)}%")
        else:
            reasons.append("近 7 天数量持平")

    if consecutive_rise and len(trend_series) >= 3:
        tail = list(trend_series)[-3:]
        numbers = "、".join(str(int(item.get("count") or 0)) for item in tail)
        reasons.append(f"近 3 次检测数量分别为 {numbers}，呈持续上升趋势")

    if stage_factor >= 1.1 and growth_stage:
        reasons.append(f"当前处于{growth_stage}，属于高风险生育阶段（生育期系数 {stage_factor:.1f}）")

    if entry is not None and temperature is not None and humidity is not None:
        incidence = entry.high_incidence or {}
        temp_range = incidence.get("temp") or []
        humidity_range = incidence.get("humidity") or []
        if (
            len(temp_range) == 2
            and len(humidity_range) == 2
            and float(temp_range[0]) <= float(temperature) <= float(temp_range[1])
            and float(humidity_range[0]) <= float(humidity) <= float(humidity_range[1])
        ):
            reasons.append(
                f"当前温度 {float(temperature):g}℃、相对湿度 {float(humidity):g}% "
                f"处于高发区间（{float(temp_range[0]):g}-{float(temp_range[1]):g}℃、"
                f"{float(humidity_range[0]):g}-{float(humidity_range[1]):g}%）"
            )

    if confidence < 0.5:
        reasons.append(f"识别置信度为 {confidence:.2f}，低于 0.5，需人工复核")

    if entry is not None and confidence >= 0.5 and env_score < 0.5:
        reasons.append("当前温湿度条件不在高发区间，环境因子对风险贡献较低")

    return reasons


def assess_pest(
    pest_name: str,
    count: int,
    confidence: float,
    *,
    crop: str,
    growth_stage: str,
    history: Iterable[Mapping[str, Any]] | None = None,
    temperature: float | None = None,
    humidity: float | None = None,
    kb: KnowledgeBase | None = None,
    today: date | None = None,
) -> PestAssessment:
    """对单种害虫执行确定性风险评分。"""
    name = (pest_name or "").strip()
    if not name:
        raise RiskInputError("害虫名称不能为空")
    try:
        count_value = int(count)
    except (TypeError, ValueError) as exc:
        raise RiskInputError("检测数量必须为整数") from exc
    if count_value < 0:
        raise RiskInputError("检测数量不能为负数")
    try:
        confidence_value = clamp(float(confidence))
    except (TypeError, ValueError) as exc:
        raise RiskInputError("识别置信度必须为数值") from exc

    knowledge = kb or get_knowledge()
    entry = knowledge.find(name)
    threshold = entry.threshold_for(crop) if entry is not None else DEFAULT_THRESHOLD
    hazard_weight = entry.hazard_weight if entry is not None else DEFAULT_HAZARD_WEIGHT
    stage_factor = entry.stage_factor(growth_stage) if entry is not None else 1.0
    series = normalize_history(history, today=today)
    trend_rate, consecutive_rise = _trend(series)

    density_ratio = count_value / max(threshold, 1.0)
    density_score = clamp(density_ratio / 2.0)
    trend_score = clamp(trend_rate / 1.0)
    stage_score = clamp((stage_factor - 0.6) / 0.6)
    env_score = _env_score(entry, temperature, humidity)
    hazard_score = clamp((hazard_weight - 0.5) / 1.0)
    sudden_rise = trend_rate >= 0.5 or consecutive_rise

    if count_value == 0:
        density_score = 0.0
        trend_score = 0.0
        stage_score = 0.0
        env_score = 0.0
        hazard_score = 0.0
        raw_score = 0.0
    else:
        raw_score = 100.0 * (
            WEIGHT_DENSITY * density_score
            + WEIGHT_TREND * trend_score
            + WEIGHT_STAGE * stage_score
            + WEIGHT_ENV * env_score
            + WEIGHT_HAZARD * hazard_score
        )
    confidence_factor = _confidence_factor(confidence_value)
    score = 0 if count_value == 0 else int(round(raw_score * confidence_factor))
    if count_value == 0:
        level = LEVEL_LOW
    elif score < 30:
        level = LEVEL_LOW
    elif score < 55:
        level = LEVEL_MEDIUM
    elif score < 85:
        level = LEVEL_HIGH
    else:
        level = LEVEL_SEVERE

    reasons = _build_reasons(
        pest_name=name,
        count=count_value,
        confidence=confidence_value,
        threshold=threshold,
        density_ratio=density_ratio,
        kb_matched=entry is not None,
        matched_name=entry.display_name if entry is not None else None,
        trend_series=series,
        trend_rate=trend_rate,
        consecutive_rise=consecutive_rise,
        stage_factor=stage_factor,
        growth_stage=growth_stage,
        env_score=env_score,
        entry=entry,
        temperature=temperature,
        humidity=humidity,
    )

    breakdown = FactorBreakdown(
        threshold=threshold,
        density_ratio=density_ratio,
        density_score=density_score,
        trend_rate=trend_rate,
        trend_score=trend_score,
        stage_factor=stage_factor,
        stage_score=stage_score,
        env_score=env_score,
        hazard_weight=hazard_weight,
        hazard_score=hazard_score,
        raw_score=raw_score,
        confidence_factor=confidence_factor,
        contributions={
            "density": 100.0 * WEIGHT_DENSITY * density_score,
            "trend": 100.0 * WEIGHT_TREND * trend_score,
            "stage": 100.0 * WEIGHT_STAGE * stage_score,
            "env": 100.0 * WEIGHT_ENV * env_score,
            "hazard": 100.0 * WEIGHT_HAZARD * hazard_score,
        },
    )

    return PestAssessment(
        pest_name=name,
        count=count_value,
        confidence=confidence_value,
        score=score,
        level=level,
        reasons=tuple(reasons),
        factor_breakdown=breakdown,
        threshold=threshold,
        kb_matched=entry is not None,
        entry_id=entry.id if entry is not None else None,
        matched_name=entry.display_name if entry is not None else None,
        trend_series=tuple(series),
        trend_rate=trend_rate,
        stage_factor=stage_factor,
        sudden_rise=sudden_rise,
        consecutive_rise=consecutive_rise,
    )


def assess(
    items: Iterable[Mapping[str, Any]] | None,
    *,
    crop: str,
    growth_stage: str,
    plot_id: str = "",
    history: Iterable[Mapping[str, Any]] | None = None,
    temperature: float | None = None,
    humidity: float | None = None,
    kb: KnowledgeBase | None = None,
    today: date | None = None,
) -> RiskAssessment:
    """执行多害虫风险评估，整体等级取风险最高项。"""
    crop_name = (crop or "").strip()
    stage_name = (growth_stage or "").strip()
    if not crop_name:
        raise RiskInputError("作物不能为空")
    if not stage_name:
        raise RiskInputError("生育期不能为空")
    rows = list(items or [])
    if not rows:
        raise RiskInputError("至少需要一个害虫检测项")

    knowledge = kb or get_knowledge()
    normalized_history = normalize_history(history, today=today)
    assessments: list[PestAssessment] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise RiskInputError("害虫检测项格式不正确")
        assessments.append(
            assess_pest(
                str(row.get("pest_name") or ""),
                row.get("count"),  # type: ignore[arg-type]
                row.get("confidence", 0.0),  # type: ignore[arg-type]
                crop=crop_name,
                growth_stage=stage_name,
                history=normalized_history,
                temperature=temperature,
                humidity=humidity,
                kb=knowledge,
                today=today,
            )
        )

    assessments.sort(key=lambda item: (item.score, item.count), reverse=True)
    main = assessments[0]
    reasons = list(main.reasons)
    if len(assessments) > 1:
        others = "、".join(item.pest_name for item in assessments[1:])
        reasons.append(f"同时检出 {len(assessments)} 种害虫，主害虫为 {main.pest_name}，其余为 {others}")

    return RiskAssessment(
        items=tuple(assessments),
        level=main.level,
        score=main.score,
        crop=crop_name,
        growth_stage=stage_name,
        plot_id=(plot_id or "").strip(),
        reasons=tuple(reasons),
        trend_series=main.trend_series,
        kb_matched=all(item.kb_matched for item in assessments),
        kb_missing=any(not item.kb_matched for item in assessments),
        low_confidence=main.confidence < 0.5,
        multi_pest=len(assessments) > 1,
        sudden_rise=any(item.sudden_rise for item in assessments) or main.sudden_rise,
        temperature=temperature,
        humidity=humidity,
    )
