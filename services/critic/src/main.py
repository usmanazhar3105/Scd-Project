import logging

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from src.claude_critic import claude_critic, relevance_challenge
from src.config import settings
from src.injection_filter import has_injection
from src.kb_client import get_cards_text
from src.schemas import (
    ApprovalRequest,
    ApprovalResponse,
    ChallengeRequest,
    ChallengeResponse,
    CheckRequest,
    CheckResponse,
    ClaimResult,
    HealthResponse,
    ReadyResponse,
    ScreenRequest,
    ScreenResponse,
)

logger = logging.getLogger("critic_main")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="idea-validator-critic", version="1.0.0")


async def _count_blocked_injection() -> None:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(f"{settings.AGENTOPS_URL}/events/injection-blocked")
    except Exception as exc:
        logger.warning("Could not count the blocked input in M13: %s", exc)


# ---------------------------------------------------------------------------
# Injection Defence — implemented as a FastAPI middleware (not BaseHTTPMiddleware)
# Using @app.middleware("http") which is properly cache-aware
# ---------------------------------------------------------------------------


@app.middleware("http")
async def injection_defence_middleware(request: Request, call_next):
    # Only inspect requests with a body
    if request.method in ("POST", "PUT", "PATCH"):
        try:
            # Starlette caches the body after first read; downstream handlers
            # still receive it via the cached _body attribute
            body_bytes = await request.body()
            if body_bytes:
                text = body_bytes.decode("utf-8", errors="replace")
                if has_injection(text):
                    logger.warning(
                        "Injection attempt detected on %s — blocked.", request.url.path
                    )
                    await _count_blocked_injection()
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "injection_attempt"},
                    )
        except Exception as exc:
            logger.debug("Could not read request body in middleware: %s", exc)

    return await call_next(request)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="critic")


@app.get("/ready", response_model=ReadyResponse)
async def ready() -> ReadyResponse:
    return ReadyResponse(
        status="ready",
        kb_service=settings.KB_SERVICE_URL,
        claude_model=settings.CLAUDE_MODEL,
    )


@app.post("/screen", response_model=ScreenResponse)
async def screen(request: ScreenRequest) -> ScreenResponse:
    """Input rail. The middleware has already refused a hostile text with 400."""
    return ScreenResponse(blocked=False)


@app.post("/check", response_model=CheckResponse)
async def check(request: CheckRequest) -> CheckResponse:
    results: list[ClaimResult] = []
    for claim in request.claims:
        evidence_text = await get_cards_text(claim.evidence_ids)
        if not evidence_text:
            results.append(
                ClaimResult(
                    claim=claim.text,
                    supported=False,
                    reason="No cited evidence could be read.",
                )
            )
            continue
        verdict = await claude_critic.verify_claim(claim.text, evidence_text)
        results.append(
            ClaimResult(
                claim=claim.text,
                supported=verdict.get("supported", False),
                reason=verdict.get("reason", ""),
            )
        )
    return CheckResponse(results=results)


@app.post("/challenge", response_model=ChallengeResponse)
async def challenge(request: ChallengeRequest) -> ChallengeResponse:
    # 1. Fetch evidence from KB
    evidence_text = await get_cards_text(request.evidence_ids)
    if not evidence_text:
        raise HTTPException(
            status_code=503,
            detail="The cited evidence could not be read, so nothing was re-checked.",
        )

    # 2. The skeptic argues. Without a model, check that the evidence is on topic.
    objection = await claude_critic.argue_against(request.claim, request.idea, evidence_text)
    if objection:
        # 3. Keep the objection only if the evidence supports it.
        verify_result = await claude_critic.verify_claim(objection, evidence_text)
        upheld = bool(verify_result.get("supported", False))
    else:
        outcome = relevance_challenge(request.idea, evidence_text)
        objection, upheld = outcome["objection"], outcome["upheld"]

    return ChallengeResponse(
        upheld=upheld,
        objection=objection,
        evidence_ids=request.evidence_ids if upheld else [],
    )


@app.post("/approval-required", response_model=ApprovalResponse)
async def approval_required(request: ApprovalRequest) -> ApprovalResponse:
    threshold = settings.BUDGET_THRESHOLD
    requires = request.estimated_cost > threshold
    reason = (
        f"Estimated cost ${request.estimated_cost:.4f} exceeds approval threshold ${threshold:.2f}."
        if requires
        else f"Estimated cost ${request.estimated_cost:.4f} is within threshold ${threshold:.2f}."
    )
    return ApprovalResponse(
        requires_approval=requires,
        estimated_cost=request.estimated_cost,
        reason=reason,
    )
