"""
角色与权限依赖。

当前项目使用 User.role 和 User.is_superuser 做轻量 RBAC：
- admin：管理员
- operator：操作员
- user：普通用户
"""
from fastapi import Depends, HTTPException, status

from app.core.users import current_active_user
from app.models.user import User


ROLE_ADMIN = "admin"
ROLE_OPERATOR = "operator"
ROLE_USER = "user"


def has_role(user: User, *roles: str) -> bool:
    if user is None:
        return False
    if getattr(user, "is_superuser", False):
        return True
    return getattr(user, "role", ROLE_USER) in roles


def require_roles(*roles: str):
    async def checker(user: User = Depends(current_active_user)) -> User:
        if not has_role(user, *roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问该资源",
            )
        return user

    return checker


require_admin = require_roles(ROLE_ADMIN)
require_operator = require_roles(ROLE_ADMIN, ROLE_OPERATOR)
require_user = require_roles(ROLE_ADMIN, ROLE_OPERATOR, ROLE_USER)
