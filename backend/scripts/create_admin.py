"""创建或更新管理员账号。

用法：
    set ADMIN_EMAIL=admin@example.com
    set ADMIN_PASSWORD=Admin123456
    python scripts/create_admin.py
"""
import asyncio
import os
import sys
from pathlib import Path

from fastapi_users.password import PasswordHelper
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import engine  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.audit import AuditLog  # noqa: E402,F401
from app.models.detection import Detection  # noqa: E402,F401
from app.models.history import History  # noqa: E402,F401
from app.models.model_config import ModelConfig  # noqa: E402,F401


async def main() -> None:
    email = os.getenv("ADMIN_EMAIL", "admin@example.com")
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD", "Admin123456")
    password_hash = PasswordHelper().hash(password)

    async with AsyncSession(engine) as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalars().first()
        if user is None:
            user = User(
                email=email,
                username=username,
                hashed_password=password_hash,
                is_active=True,
                is_verified=True,
                is_superuser=True,
                role="admin",
            )
            session.add(user)
        else:
            user.username = username
            user.hashed_password = password_hash
            user.is_active = True
            user.is_verified = True
            user.is_superuser = True
            user.role = "admin"
        await session.commit()
        print(f"管理员已创建/更新：{email}")


if __name__ == "__main__":
    asyncio.run(main())
