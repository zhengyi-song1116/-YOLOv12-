from fastapi import APIRouter
from app.api import (
    admin,
    ai_analysis,
    audit,
    detection,
    knowledge,
    model_config,
    risk,
    statistics,
    work_orders,
)
from app.api.api import api_router as user_api_router

router = APIRouter()

# 包括现有的API
router.include_router(detection.router, prefix="/detection", tags=["Detection"])
# 如果有视频和批处理路由，请确保它们存在
# router.include_router(video.router, prefix="/video", tags=["Video"])
# router.include_router(batch.router, prefix="/batch", tags=["Batch"])

# 包括AI分析路由
router.include_router(ai_analysis.router, prefix="/ai-analysis", tags=["AI-Analysis"])

# 知识增强虫情闭环：知识库、风险预警、处置工单
router.include_router(knowledge.router, prefix="/knowledge", tags=["Knowledge"])
router.include_router(risk.router, prefix="/risk", tags=["Risk"])
router.include_router(work_orders.router, prefix="/work-orders", tags=["WorkOrders"])

# 管理员、统计、模型配置和审计日志
router.include_router(admin.router, prefix="/admin", tags=["Admin"])
router.include_router(statistics.router, prefix="/statistics", tags=["Statistics"])
router.include_router(model_config.router, prefix="/model-config", tags=["ModelConfig"])
router.include_router(audit.router, prefix="/audit", tags=["Audit"])

# 包括新的用户API
router.include_router(user_api_router, prefix="")
