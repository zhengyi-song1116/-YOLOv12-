"""管理员接口：用户管理、角色管理和审计日志写入。"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.roles import require_admin
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas.admin import ActiveUpdate, AdminUserRead, RoleUpdate, UserListResponse
from app.schemas.audit import AuditLogRead


router = APIRouter(dependencies=[Depends(require_admin)])


def _user_dict(user: User) -> dict:
    return AdminUserRead(
        id=user.id,
        email=user.email,
        username=getattr(user, "username", None),
        role=getattr(user, "role", "user") or "user",
        is_active=bool(getattr(user, "is_active", True)),
        is_superuser=bool(getattr(user, "is_superuser", False)),
        is_verified=bool(getattr(user, "is_verified", False)),
    ).model_dump()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _audit(
    session: AsyncSession,
    *,
    user_id: int | None,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    detail: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    log = AuditLog(
        user_id=user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
        ip_address=ip_address,
    )
    session.add(log)
    return log


async def _get_user_or_404(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user


@router.get("/users", response_model=UserListResponse)
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
):
    total = await session.scalar(select(func.count()).select_from(User)) or 0
    result = await session.execute(
        select(User).order_by(User.id).offset((page - 1) * page_size).limit(page_size)
    )
    users = result.scalars().all()
    return {
        "items": [_user_dict(user) for user in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/users/{user_id}/role", response_model=AdminUserRead)
async def update_user_role(
    user_id: int,
    payload: RoleUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    user = await _get_user_or_404(session, user_id)
    user.role = payload.role
    user.is_superuser = payload.role == "admin"
    _audit(
        session,
        user_id=current_user.id,
        action="update_user_role",
        target_type="user",
        target_id=str(user_id),
        detail=f"role={payload.role}",
        ip_address=_client_ip(request),
    )
    await session.commit()
    await session.refresh(user)
    return _user_dict(user)


@router.patch("/users/{user_id}/active", response_model=AdminUserRead)
async def update_user_active(
    user_id: int,
    payload: ActiveUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if user_id == current_user.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="不能禁用当前登录管理员")
    user = await _get_user_or_404(session, user_id)
    user.is_active = payload.is_active
    _audit(
        session,
        user_id=current_user.id,
        action="update_user_active",
        target_type="user",
        target_id=str(user_id),
        detail=f"is_active={payload.is_active}",
        ip_address=_client_ip(request),
    )
    await session.commit()
    await session.refresh(user)
    return _user_dict(user)


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能删除当前登录管理员")
    user = await _get_user_or_404(session, user_id)
    _audit(
        session,
        user_id=current_user.id,
        action="delete_user",
        target_type="user",
        target_id=str(user_id),
        detail=f"email={user.email}",
        ip_address=_client_ip(request),
    )
    await session.delete(user)
    await session.commit()
    return {"status": "success", "user_id": user_id}


@router.get("/audit-logs")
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
    logs = result.scalars().all()
    items = [AuditLogRead.model_validate(item).model_dump() for item in logs]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.delete("/audit-logs")
async def clear_audit_logs(
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    _audit(
        session,
        user_id=current_user.id,
        action="clear_audit_logs",
        target_type="audit_log",
        detail="clear all audit logs",
        ip_address=_client_ip(request),
    )
    await session.execute(delete(AuditLog))
    await session.commit()
    return {"status": "success"}
