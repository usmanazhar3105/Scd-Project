import uuid

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.enums import ComputeEnum, GoalEnum


class ProfileBase(BaseModel):
    skills: list[str] = Field(
        default_factory=list, description="List of user skills (JSON array)"
    )
    hours_per_week: int = Field(
        ge=0, le=168, default=0, description="Hours available per week"
    )
    weeks_available: int = Field(ge=0, default=0, description="Weeks available to work")
    team_size: int = Field(ge=1, default=1, description="Size of the team")
    compute: ComputeEnum = Field(
        default=ComputeEnum.laptop, description="Available compute environment"
    )
    goal: GoalEnum = Field(default=GoalEnum.startup, description="Project goal preset")
    interests: list[str] = Field(
        default_factory=list, description="List of domain interests (JSON array)"
    )


class ProfileCreate(ProfileBase):
    user_id: uuid.UUID


class ProfileUpdate(BaseModel):
    skills: list[str] | None = None
    hours_per_week: int | None = Field(default=None, ge=0, le=168)
    weeks_available: int | None = Field(default=None, ge=0)
    team_size: int | None = Field(default=None, ge=1)
    compute: ComputeEnum | None = None
    goal: GoalEnum | None = None
    interests: list[str] | None = None


class ProfileResponse(ProfileBase):
    user_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)
