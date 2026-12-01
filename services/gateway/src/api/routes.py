from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.approvals import router as approvals_router
from src.api.auth import router as auth_router
from src.api.ideas import router as ideas_router
from src.api.profile import router as profile_router
from src.api.runs import router as runs_router
from src.database import get_db

router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK, tags=["Health"])
async def health_check() -> dict[str, str]:
    """Basic liveness probe."""
    return {"status": "healthy"}


@router.get("/ready", status_code=status.HTTP_200_OK, tags=["Health"])
async def readiness_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    """Readiness probe checking database connectivity."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection error: {str(e)}",
        ) from e


# Include domain routers
router.include_router(auth_router)
router.include_router(profile_router)
router.include_router(ideas_router)
router.include_router(runs_router)
router.include_router(approvals_router)
