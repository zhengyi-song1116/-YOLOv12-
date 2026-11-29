"""审计日志查询接口。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.roles import require_admin
from app.models.audit import AuditLog
from app.schemas.audit import AuditLogRead


router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("/")
async def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
):
    total = await session.scalar(select(func.count()).select_from(AuditLog)) or 0
    result = await session.execute(
        select(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [
        AuditLogRead.model_validate(item).model_dump()
        for item in result.scalars().all()
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}
