from pydantic import BaseModel, ConfigDict, Field


class TraceIndexBase(BaseModel):
    cost: float = Field(ge=0.0, default=0.0, description="Cost in USD")
    latency: float = Field(ge=0.0, default=0.0, description="Latency in seconds")
    status: str = Field(max_length=50, default="completed", description="Trace status")


class TraceIndexCreate(TraceIndexBase):
    run_id: str = Field(..., max_length=64, description="Orchestrator run identifier")


class TraceIndexResponse(TraceIndexBase):
    run_id: str

    model_config = ConfigDict(from_attributes=True)
