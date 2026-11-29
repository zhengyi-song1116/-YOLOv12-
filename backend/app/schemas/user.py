from fastapi_users import schemas
from pydantic import EmailStr

class UserRead(schemas.BaseUser[int]):
    username: str
    role: str = "user"

class UserCreate(schemas.BaseUserCreate):
    username: str
    
    # 添加兼容方法
    def create_update_dict(self):
        return {
            "username": self.username,
            "email": self.email,
            "password": self.password,
            "is_active": True,
            "is_superuser": False,
            "is_verified": False,
            "role": "user",
        }

class UserUpdate(schemas.BaseUserUpdate):
    username: str | None = None
