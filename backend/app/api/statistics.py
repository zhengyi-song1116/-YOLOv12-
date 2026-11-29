"""统计接口。"""
from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.roles import require_operator
from app.models.audit import AuditLog
from app.models.detection import Detection
from app.models.history import History
from app.models.user import User
from app.schemas.statistics import ClassCount, StatsOverview


router = APIRouter(dependencies=[Depends(require_operator)])


@router.get("/overview", response_model=StatsOverview)
async def stats_overview(session: AsyncSession = Depends(get_db)):
    user_count = await session.scalar(select(func.count()).select_from(User)) or 0
    detection_count = await session.scalar(select(func.count()).select_from(Detection)) or 0
    history_count = await session.scalar(select(func.count()).select_from(History)) or 0
    audit_count = await session.scalar(select(func.count()).select_from(AuditLog)) or 0

    result = await session.execute(select(Detection.results))
    counter: Counter[str] = Counter()
    for (payload,) in result.all():
        if not payload:
            continue
        rows = payload if isinstance(payload, list) else [payload]
        for row in rows:
            if isinstance(row, dict):
                name = row.get("class") or row.get("class_name") or row.get("name")
                if name:
                    counter[str(name)] += 1

    return StatsOverview(
        user_count=user_count,
        detection_count=detection_count,
        history_count=history_count,
        audit_count=audit_count,
        class_distribution=[
            ClassCount(name=name, count=count)
            for name, count in counter.most_common()
        ],
    )
