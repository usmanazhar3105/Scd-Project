from pydantic import BaseModel


class Claim(BaseModel):
    text: str
    evidence_ids: list[str] = []


class ClaimResult(BaseModel):
    claim: str
    supported: bool
    reason: str


class CheckRequest(BaseModel):
    claims: list[Claim]


class CheckResponse(BaseModel):
    results: list[ClaimResult]


class ChallengeRequest(BaseModel):
    claim: str
    evidence_ids: list[str]
    idea: str


class ChallengeResponse(BaseModel):
    upheld: bool
    objection: str
    evidence_ids: list[str]


class ScreenRequest(BaseModel):
    text: str


class ScreenResponse(BaseModel):
    blocked: bool


class ApprovalRequest(BaseModel):
    estimated_cost: float
    context: str | None = None


class ApprovalResponse(BaseModel):
    requires_approval: bool
    estimated_cost: float
    reason: str


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    kb_service: str
    claude_model: str
