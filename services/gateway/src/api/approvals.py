import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db
from src.limiter import limiter
from src.models.approval import Approval
from src.schemas.approval import ApprovalCreate, ApprovalResponse

router = APIRouter(tags=["Approvals"])


@router.post(
    "/approve",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Store an approval or decline decision",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def store_approval_decision(
    request: Request,
    payload: ApprovalCreate,
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    approval = Approval(
        id=uuid.uuid4(),
        run_id=payload.run_id,
        action=payload.action,
        decision=payload.decision,
    )
    db.add(approval)
    await db.commit()
    await db.refresh(approval)

    return ApprovalResponse.model_validate(approval)
