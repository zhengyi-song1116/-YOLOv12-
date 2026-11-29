"""处置工单接口：创建、指派、复核、照片、关闭、取消与统计。"""
from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.roles import (
    ROLE_EXPERT,
    ROLE_OPERATOR,
    ROLE_USER,
    effective_role,
    require_admin,
    require_expert,
    require_field_staff,
    require_user,
)
from app.domain import work_order as domain
from app.models.risk_alert import RiskAlert
from app.models.user import User
from app.models.work_order import WorkOrder
from app.schemas.work_order import (
    WorkOrderAssign,
    WorkOrderCancel,
    WorkOrderClose,
    WorkOrderCreate,
    WorkOrderListResponse,
    WorkOrderRead,
    WorkOrderReview,
    WorkOrderStatsResponse,
)

router = APIRouter()

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_DISPOSAL_DIR = _BACKEND_DIR / "app" / "static" / "disposal"
_ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
_MAX_PHOTO_BYTES = 5 * 1024 * 1024


def _raise_error(exc: domain.WorkOrderError) -> None:
    """把领域错误映射为 HTTP 状态码：权限类 403，状态与参数类 400。"""
    message = str(exc)
    if "状态" in message:
        code = 400
    elif message.startswith("仅") or "无权" in message:
        code = 403
    else:
        code = 400
    raise HTTPException(status_code=code, detail=message) from exc


def _to_domain(row: WorkOrder) -> domain.WorkOrder:
    return domain.WorkOrder(
        id=row.id,
        alert_id=row.alert_id,
        plot_id=row.plot_id,
        pest_name=row.pest_name,
        risk_level=row.risk_level,
        title=row.title,
        description=row.description or "",
        priority=row.priority or 4,
        status=row.status,
        assignee_id=row.assignee_id,
        assignee_name=row.assignee_name,
        assignee_role=row.assignee_role,
        created_by=row.created_by,
        created_at=row.created_at or datetime.now(),
        due_at=row.due_at,
        assigned_at=row.assigned_at,
        review_record=row.review_record,
        photos_before=list(row.photos_before or []),
        photos_after=list(row.photos_after or []),
        closed_at=row.closed_at,
        close_note=row.close_note,
        effectiveness=row.effectiveness,
        cancel_reason=row.cancel_reason,
    )


def _sync(row: WorkOrder, order: domain.WorkOrder) -> None:
    row.status = order.status
    row.assignee_id = order.assignee_id
    row.assignee_name = order.assignee_name
    row.assignee_role = order.assignee_role
    row.due_at = order.due_at
    row.assigned_at = order.assigned_at
    row.review_record = order.review_record
    row.photos_before = list(order.photos_before)
    row.photos_after = list(order.photos_after)
    row.closed_at = order.closed_at
    row.close_note = order.close_note
    row.effectiveness = order.effectiveness
    row.cancel_reason = order.cancel_reason


def _new_row(order: domain.WorkOrder) -> WorkOrder:
    return WorkOrder(
        id=order.id,
        alert_id=order.alert_id,
        plot_id=order.plot_id,
        pest_name=order.pest_name,
        risk_level=order.risk_level,
        priority=order.priority,
        title=order.title,
        description=order.description,
        status=order.status,
        assignee_id=order.assignee_id,
        assignee_name=order.assignee_name,
        assignee_role=order.assignee_role,
        created_by=order.created_by,
        created_at=order.created_at,
        due_at=order.due_at,
        assigned_at=order.assigned_at,
        review_record=order.review_record,
        photos_before=list(order.photos_before),
        photos_after=list(order.photos_after),
        closed_at=order.closed_at,
        close_note=order.close_note,
        effectiveness=order.effectiveness,
        cancel_reason=order.cancel_reason,
    )


def _alert_summary(alert: RiskAlert | None) -> dict[str, Any] | None:
    if alert is None:
        return None
    return {
        "id": alert.id,
        "plot_id": alert.plot_id,
        "crop": alert.crop,
        "growth_stage": alert.growth_stage,
        "pest_name": alert.pest_name,
        "risk_level": alert.risk_level,
        "risk_score": alert.risk_score,
        "status": alert.status,
        "created_at": alert.created_at.isoformat() if alert.created_at else None,
    }


def _payload(row: WorkOrder, alert: RiskAlert | None = None) -> dict[str, Any]:
    payload = _to_domain(row).to_dict()
    payload["alert_summary"] = _alert_summary(alert)
    return payload


async def _get_order(session: AsyncSession, order_id: str) -> WorkOrder:
    row = await session.get(WorkOrder, order_id)
    if row is None:
        raise HTTPException(status_code=404, detail="工单不存在")
    return row


async def _get_alert(session: AsyncSession, alert_id: str | None) -> RiskAlert | None:
    if not alert_id:
        return None
    return await session.get(RiskAlert, alert_id)


def _ensure_assignee(row: WorkOrder, current_user: User) -> None:
    if row.assignee_id is None or int(row.assignee_id) != int(current_user.id):
        raise HTTPException(status_code=403, detail="仅被指派人可以执行该操作")


def _ensure_can_view(row: WorkOrder, current_user: User) -> None:
    role = effective_role(current_user)
    if role == ROLE_USER and row.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="无权访问该工单")


@router.post("", response_model=WorkOrderRead)
async def create_order(
    payload: WorkOrderCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_field_staff),
) -> WorkOrderRead:
    """由风险预警创建处置工单，可选直接指派。"""
    alert_id = (payload.alert_id or "").strip()
    if not alert_id:
        raise HTTPException(status_code=400, detail="必须提供预警编号")
    alert = await session.get(RiskAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="预警不存在")

    try:
        order = domain.create_work_order(
            order_id=str(uuid.uuid4()),
            alert_id=alert.id,
            plot_id=alert.plot_id,
            pest_name=alert.pest_name,
            risk_level=alert.risk_level,
            created_by=current_user.id,
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
        )
        if payload.assignee_id is not None:
            target = await session.get(User, payload.assignee_id)
            if target is None:
                raise HTTPException(status_code=404, detail="指派用户不存在")
            target_role = target.role if target.role in (ROLE_OPERATOR, ROLE_EXPERT) else None
            if target_role is None:
                raise HTTPException(status_code=400, detail="工单只能指派给操作员或农技专家")
            order.assign(
                current_user,
                target.id,
                assignee_name=target.username,
                assignee_role=target_role,
            )
    except domain.WorkOrderError as exc:
        _raise_error(exc)

    row = _new_row(order)
    session.add(row)
    alert.status = "processing"
    await session.commit()
    await session.refresh(row)
    return WorkOrderRead(**_payload(row, alert))


@router.get("", response_model=WorkOrderListResponse)
async def list_orders(
    status: str | None = Query(None),
    plot_id: str | None = Query(None),
    mine: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_user),
) -> WorkOrderListResponse:
    """查询工单列表：农户仅可见自己创建的，其他角色可看全部或仅自己相关。"""
    stmt = select(WorkOrder)
    role = effective_role(current_user)
    if role == ROLE_USER:
        stmt = stmt.where(WorkOrder.created_by == current_user.id)
    elif role in (ROLE_OPERATOR, ROLE_EXPERT) and mine:
        stmt = stmt.where(
            or_(
                WorkOrder.assignee_id == current_user.id,
                WorkOrder.created_by == current_user.id,
            )
        )
    if status:
        stmt = stmt.where(WorkOrder.status == status)
    if plot_id:
        stmt = stmt.where(WorkOrder.plot_id == plot_id)
    stmt = stmt.order_by(WorkOrder.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    items = [WorkOrderRead(**_payload(row)) for row in rows]
    return WorkOrderListResponse(items=items, total=len(items), limit=limit)


@router.get("/stats", response_model=WorkOrderStatsResponse)
async def order_stats(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_field_staff),
) -> WorkOrderStatsResponse:
    """返回工单完成率、平均关闭时长、效果分布、逾期与重复预警统计。"""
    rows = (await session.execute(select(WorkOrder))).scalars().all()
    return WorkOrderStatsResponse(**domain.compute_stats(rows))


@router.get("/{order_id}", response_model=WorkOrderRead)
async def get_order(
    order_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_user),
) -> WorkOrderRead:
    """返回工单详情，包含关联预警摘要与照片。"""
    row = await _get_order(session, order_id)
    _ensure_can_view(row, current_user)
    alert = await _get_alert(session, row.alert_id)
    return WorkOrderRead(**_payload(row, alert))


@router.patch("/{order_id}/assign", response_model=WorkOrderRead)
async def assign_order(
    order_id: str,
    payload: WorkOrderAssign,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_expert),
) -> WorkOrderRead:
    """指派工单给操作员或农技专家。"""
    row = await _get_order(session, order_id)
    if payload.assignee_id is None:
        raise HTTPException(status_code=400, detail="必须指定处置人")
    target = await session.get(User, payload.assignee_id)
    if target is None:
        raise HTTPException(status_code=404, detail="指派用户不存在")
    assignee_role = payload.assignee_role or target.role or ROLE_OPERATOR
    if assignee_role not in (ROLE_OPERATOR, ROLE_EXPERT):
        raise HTTPException(status_code=400, detail="工单只能指派给操作员或农技专家")

    order = _to_domain(row)
    try:
        order.assign(
            current_user,
            target.id,
            assignee_name=payload.assignee_name or target.username,
            assignee_role=assignee_role,
        )
    except domain.WorkOrderError as exc:
        _raise_error(exc)
    _sync(row, order)
    await session.commit()
    await session.refresh(row)
    alert = await _get_alert(session, row.alert_id)
    return WorkOrderRead(**_payload(row, alert))


@router.post("/{order_id}/review", response_model=WorkOrderRead)
async def review_order(
    order_id: str,
    payload: WorkOrderReview,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_field_staff),
) -> WorkOrderRead:
    """提交现场复核记录，工单进入处置中状态。"""
    row = await _get_order(session, order_id)
    _ensure_assignee(row, current_user)
    order = _to_domain(row)
    try:
        order.submit_review(
            current_user,
            notes=payload.notes,
            sample_points=payload.sample_points,
            observed_count=payload.observed_count,
            photos_before=payload.photos_before,
        )
    except domain.WorkOrderError as exc:
        _raise_error(exc)
    _sync(row, order)
    await session.commit()
    await session.refresh(row)
    alert = await _get_alert(session, row.alert_id)
    return WorkOrderRead(**_payload(row, alert))


@router.post("/{order_id}/photos")
async def upload_photos(
    order_id: str,
    files: list[UploadFile] = File(...),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_field_staff),
) -> dict[str, Any]:
    """上传处置后照片（jpg/png/webp，单张 <=5MB），返回可访问 URL。"""
    row = await _get_order(session, order_id)
    _ensure_assignee(row, current_user)
    if not files:
        raise HTTPException(status_code=400, detail="请至少选择一张照片")
    if row.status != domain.STATUS_IN_PROGRESS:
        raise HTTPException(status_code=400, detail="仅处置中状态的工单可以上传处置后照片")

    order = _to_domain(row)
    target_dir = _DISPOSAL_DIR / str(row.id)
    target_dir.mkdir(parents=True, exist_ok=True)
    uploaded: list[dict[str, Any]] = []
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        content_type = (file.content_type or "").lower()
        if suffix not in _ALLOWED_SUFFIXES or content_type not in _ALLOWED_CONTENT_TYPES:
            raise HTTPException(status_code=400, detail="仅支持 jpg/png/webp 格式的照片")
        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="照片内容不能为空")
        if len(data) > _MAX_PHOTO_BYTES:
            raise HTTPException(status_code=400, detail="单张照片不能超过 5MB")
        filename = f"{uuid.uuid4().hex}{suffix}"
        (target_dir / filename).write_bytes(data)
        url = f"/api/static/disposal/{row.id}/{filename}"
        try:
            order.add_after_photo(current_user, url)
        except domain.WorkOrderError as exc:
            _raise_error(exc)
        uploaded.append({"url": url, "filename": filename, "size": len(data)})

    _sync(row, order)
    await session.commit()
    await session.refresh(row)
    return {
        "order_id": row.id,
        "urls": [item["url"] for item in uploaded],
        "photos_after": list(row.photos_after or []),
        "items": uploaded,
    }


@router.post("/{order_id}/close", response_model=WorkOrderRead)
async def close_order(
    order_id: str,
    payload: WorkOrderClose,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_field_staff),
) -> WorkOrderRead:
    """关闭工单并记录处置效果。"""
    row = await _get_order(session, order_id)
    order = _to_domain(row)
    try:
        order.close(
            current_user,
            effectiveness=payload.effectiveness,
            close_note=payload.close_note,
        )
    except domain.WorkOrderError as exc:
        _raise_error(exc)
    _sync(row, order)
    alert = await _get_alert(session, row.alert_id)
    if alert is not None:
        alert.status = "closed"
    await session.commit()
    await session.refresh(row)
    return WorkOrderRead(**_payload(row, alert))


@router.post("/{order_id}/cancel", response_model=WorkOrderRead)
async def cancel_order(
    order_id: str,
    payload: WorkOrderCancel,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> WorkOrderRead:
    """取消工单（仅管理员），必须填写取消原因。"""
    row = await _get_order(session, order_id)
    order = _to_domain(row)
    try:
        order.cancel(current_user, payload.reason)
    except domain.WorkOrderError as exc:
        _raise_error(exc)
    _sync(row, order)
    alert = await _get_alert(session, row.alert_id)
    if alert is not None:
        alert.status = "cancelled"
    await session.commit()
    await session.refresh(row)
    return WorkOrderRead(**_payload(row, alert))
