import uuid

from pydantic import BaseModel, ConfigDict, Field


class ApprovalBase(BaseModel):
    run_id: str = Field(..., max_length=64, description="Orchestration run ID")
    action: str = Field(..., max_length=255, description="Action requiring approval")
    decision: str = Field(
        ..., max_length=50, description="Decision (e.g. APPROVED, REJECTED, PENDING)"
    )


class ApprovalCreate(ApprovalBase):
    pass


class ApprovalResponse(ApprovalBase):
    id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)
