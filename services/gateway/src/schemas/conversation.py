import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ConversationTurn(BaseModel):
    role: str = Field(
        ..., description="Role of the participant (user, assistant, critic, etc.)"
    )
    content: str = Field(..., description="Message text or output")
    timestamp: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationBase(BaseModel):
    turns: list[dict[str, Any]] = Field(
        default_factory=list, description="Array of JSON turn objects"
    )


class ConversationCreate(ConversationBase):
    idea_id: uuid.UUID


class ConversationResponse(ConversationBase):
    idea_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)
