"""带用户隔离的检测历史接口。

使用原始 SQL 兼容已有 history 表，并通过启动迁移增加 user_id 字段。
"""
import json
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.roles import ROLE_ADMIN
from app.core.users import current_active_user
from app.models.user import User


router = APIRouter(prefix="/history", tags=["history"])


class HistoryCreate(BaseModel):
    id: Optional[str] = None
    timestamp: Optional[datetime] = None
    type: str
    filename: str
    thumbnail: Optional[str] = None
    result: Optional[object] = None


class HistoryResponse(BaseModel):
    id: str
    user_id: Optional[int] = None
    timestamp: Optional[datetime] = None
    type: str
    filename: str
    thumbnail: Optional[str] = None
    result: Optional[object] = None


def _is_admin(user: User) -> bool:
    return bool(getattr(user, "is_superuser", False) or getattr(user, "role", "") == ROLE_ADMIN)


def _row_to_dict(row) -> dict:
    data = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
    if isinstance(data.get("result"), str):
        try:
            data["result"] = json.loads(data["result"])
        except Exception:
            pass
    return data


@router.post("/", response_model=HistoryResponse)
async def create_history(
    payload: HistoryCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(current_active_user),
):
    history_id = payload.id or str(uuid.uuid4())
    timestamp = payload.timestamp or datetime.utcnow()
    result_json = json.dumps(payload.result, ensure_ascii=False)
    await session.execute(
        text(
            """
            INSERT INTO history (id, user_id, timestamp, type, filename, thumbnail, result)
            VALUES (:id, :user_id, :timestamp, :type, :filename, :thumbnail, CAST(:result AS JSONB))
            """
        ),
        {
            "id": history_id,
            "user_id": current_user.id,
            "timestamp": timestamp,
            "type": payload.type,
            "filename": payload.filename,
            "thumbnail": payload.thumbnail,
            "result": result_json,
        },
    )
    await session.commit()
    result = await session.execute(
        text("SELECT * FROM history WHERE id = :id"),
        {"id": history_id},
    )
    return _row_to_dict(result.mappings().first())


@router.get("/", response_model=list[HistoryResponse])
async def list_history(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    type: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(current_active_user),
):
    conditions = []
    params: dict = {"skip": skip, "limit": limit}
    if not _is_admin(current_user):
        conditions.append("user_id = :user_id")
        params["user_id"] = current_user.id
    if type:
        conditions.append("type = :type")
        params["type"] = type
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    result = await session.execute(
        text(
            f"""
            SELECT * FROM history
            {where}
            ORDER BY timestamp DESC
            OFFSET :skip LIMIT :limit
            """
        ),
        params,
    )
    return [_row_to_dict(row) for row in result.mappings().all()]


@router.get("/{history_id}", response_model=HistoryResponse)
async def get_history(
    history_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(current_active_user),
):
    result = await session.execute(
        text("SELECT * FROM history WHERE id = :id"),
        {"id": history_id},
    )
    row = result.mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="历史记录不存在")
    item = _row_to_dict(row)
    if not _is_admin(current_user) and item.get("user_id") != current_user.id:
        raise HTTPException(status_code=403, detail="无权访问该历史记录")
    return item


@router.delete("/{history_id}", status_code=204)
async def delete_history(
    history_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(current_active_user),
):
    result = await session.execute(
        text("SELECT user_id FROM history WHERE id = :id"),
        {"id": history_id},
    )
    row = result.first()
    if row is None:
        raise HTTPException(status_code=404, detail="历史记录不存在")
    if not _is_admin(current_user) and row[0] != current_user.id:
        raise HTTPException(status_code=403, detail="无权删除该历史记录")
    await session.execute(text("DELETE FROM history WHERE id = :id"), {"id": history_id})
    await session.commit()
    return None


@router.delete("/", status_code=204)
async def delete_all_history(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(current_active_user),
):
    if _is_admin(current_user):
        await session.execute(text("DELETE FROM history"))
    else:
        await session.execute(
            text("DELETE FROM history WHERE user_id = :user_id"),
            {"user_id": current_user.id},
        )
    await session.commit()
    return None
