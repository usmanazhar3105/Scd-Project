import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, description="Raw password to be hashed")


class UserInDB(UserBase):
    hash: str = Field(..., description="Password hash")


class UserResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    hash: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
