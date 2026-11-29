"""管理员接口 Schema。"""
from typing import Literal, Optional

from pydantic import BaseModel


class RoleUpdate(BaseModel):
    role: Literal["admin", "expert", "operator", "user"]


class ActiveUpdate(BaseModel):
    is_active: bool


class AdminUserRead(BaseModel):
    id: int
    email: str
    username: Optional[str] = None
    role: str = "user"
    is_active: bool = True
    is_superuser: bool = False
    is_verified: bool = False

    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    items: list[AdminUserRead]
    total: int
    page: int
    page_size: int
