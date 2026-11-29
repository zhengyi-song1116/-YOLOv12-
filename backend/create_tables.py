import asyncio
import logging
from sqlalchemy import text

# 设置日志记录
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 正确导入模型
from app.models.base import Base
from app.models.user import User  # 显式导入User模型
from app.models.history import History  # 显式导入History模型
from app.models.detection import Detection  # 显式导入Detection模型
from app.models.audit import AuditLog  # 新增审计日志模型
from app.models.model_config import ModelConfig  # 新增模型配置
from app.models.risk_alert import RiskAlert  # 知识增强虫情风险预警
from app.models.work_order import WorkOrder  # 检测—处置—反馈工单
from app.core.config import get_settings
from app.core.database import engine

settings = get_settings()
DATABASE_URL = settings.DATABASE_URL

async def create_tables():
    """创建所有数据库表"""
    logger.info(f"正在连接到数据库: {DATABASE_URL}")
    try:
        async with engine.begin() as conn:
            # 创建所有表
            await conn.run_sync(Base.metadata.create_all)

            # 兼容已有 history 表：补充 user_id 字段
            await conn.execute(
                text("ALTER TABLE history ADD COLUMN IF NOT EXISTS user_id INTEGER")
            )

            logger.info("所有数据库表已成功创建！")
            
            # 检查表是否存在
            result = await conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
            ))
            tables = [row[0] for row in result.fetchall()]
            logger.info(f"数据库中的表: {tables}")
    
    except Exception as e:
        logger.error(f"创建表时出错: {e}")

if __name__ == "__main__":
    asyncio.run(create_tables())
