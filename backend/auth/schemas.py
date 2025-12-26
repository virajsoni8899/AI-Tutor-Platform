from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, constr
from backend.auth.models import ClassEnum

PasswordStr = constr(min_length=8)

class SignupIn(BaseModel):
    email: EmailStr
    password: PasswordStr
    full_name: Optional[str] = None
    clazz: ClassEnum

class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str]
    clazz: ClassEnum
    created_at: datetime

    class Config:
        from_attributes = True

class UpdateClassIn(BaseModel):
    clazz: ClassEnum