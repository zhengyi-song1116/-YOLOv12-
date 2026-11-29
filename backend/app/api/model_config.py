"""模型配置接口。"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.roles import require_admin
from app.models.audit import AuditLog
from app.models.model_config import ModelConfig
from app.models.user import User
from app.schemas.model_config import ModelConfigRead, ModelConfigUpdate


router = APIRouter(dependencies=[Depends(require_admin)])
settings = get_settings()


def _default_config() -> dict:
    return {
        "id": None,
        "model_name": "YOLOv12-Pest",
        "model_path": settings.model_path,
        "img_size": settings.img_size,
        "conf_thresh": settings.conf_thresh,
        "updated_by": None,
        "updated_at": None,
    }


@router.get("/", response_model=ModelConfigRead)
async def get_model_config(session: AsyncSession = Depends(get_db)):
    result = await session.execute(select(ModelConfig).order_by(ModelConfig.id).limit(1))
    config = result.scalars().first()
    if config is None:
        return ModelConfigRead(**_default_config())
    return ModelConfigRead.model_validate(config)


@router.put("/", response_model=ModelConfigRead)
async def update_model_config(
    payload: ModelConfigUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await session.execute(select(ModelConfig).order_by(ModelConfig.id).limit(1))
    config = result.scalars().first()
    if config is None:
        config = ModelConfig()
        session.add(config)

    config.model_name = payload.model_name
    config.model_path = payload.model_path
    config.img_size = payload.img_size
    config.conf_thresh = payload.conf_thresh
    config.updated_by = current_user.id

    session.add(
        AuditLog(
            user_id=current_user.id,
            action="update_model_config",
            target_type="model_config",
            target_id=str(config.id or ""),
            detail=payload.model_dump_json(),
            ip_address=request.client.host if request.client else "",
        )
    )
    await session.commit()
    await session.refresh(config)
    return ModelConfigRead.model_validate(config)
