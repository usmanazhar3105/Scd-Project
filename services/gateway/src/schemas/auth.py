import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=6, max_length=128, description="User password (min 6 chars)"
    )


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, description="User password")


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: uuid.UUID
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)
