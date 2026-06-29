"""
Copy-generation endpoints — all routes are tenant-scoped via X-API-Key auth.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_tenant
from app.api.jobs import build_pipeline
from app.config import Settings, get_settings
from app.core.limiter import get_rate_limit, limiter
from app.db import repository as repo
from app.db.models import JobStatus, Tenant
from app.db.session import get_session
from app.orchestrator.pipeline import IncompleteBriefError
from app.schemas.output import CopyOutput
from app.schemas.request import CopyRequest

router = APIRouter(prefix="/v1/copy", tags=["copy"])


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class JobCreateResponse(BaseModel):
    job_id: str = Field(description="Unique identifier for the created job.")
    status: str = Field(description="Initial job status (always 'pending').")


class ResultSummary(BaseModel):
    final_content: str
    eval_score: float | None = None
    cost_usd: float | None = None
    created_at: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str = Field(description="One of: pending, running, done, failed.")
    result: ResultSummary | None = Field(
        default=None,
        description="Populated when status is 'done'.",
    )


class JobListItem(BaseModel):
    job_id: str
    status: str
    content_type: str
    created_at: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=JobCreateResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit an async copy-generation job",
    description=(
        "Creates a CopyJob (status=pending) and enqueues it in Redis via arq.  "
        "The arq worker processes the job durably — it survives API restarts.  "
        "Poll GET /v1/copy/{job_id} for status and result."
    ),
)
@limiter.limit(get_rate_limit)
async def create_copy_job(
    body: CopyRequest,
    request: Request,
    tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
) -> JobCreateResponse:
    if getattr(request.app.state, "arq_pool", None) is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job queue unavailable — use POST /v1/copy/sync instead.",
        )
    job = await repo.create_job(
        session,
        tenant_id=tenant.id,
        content_type=body.content_type.value,
        request_json=body.model_dump_json(),
    )
    await request.app.state.arq_pool.enqueue_job(
        "execute_copy_job",
        job_id=job.id,
        tenant_id=tenant.id,
        request_dict=body.model_dump(mode="json"),
    )
    return JobCreateResponse(job_id=job.id, status=job.status)


@router.get(
    "",
    response_model=list[JobListItem],
    summary="List copy jobs",
    description=(
        "Returns the calling tenant's jobs ordered newest-first.  "
        "Filter by ``status`` (pending, running, done, failed) and paginate "
        "with ``limit`` / ``offset``."
    ),
)
async def list_copy_jobs(
    tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[JobListItem]:
    jobs = await repo.list_jobs(
        session,
        tenant_id=tenant.id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [
        JobListItem(
            job_id=j.id,
            status=j.status,
            content_type=j.content_type,
            created_at=j.created_at.isoformat(),
        )
        for j in jobs
    ]


@router.get(
    "/{job_id}",
    response_model=JobStatusResponse,
    summary="Get job status and result",
    description=(
        "Returns the current status of the job.  When status is 'done', the "
        "``result`` field contains the generated copy.  Returns 404 if the job "
        "does not belong to the calling tenant."
    ),
)
async def get_copy_job(
    job_id: str,
    tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
) -> JobStatusResponse:
    job = await repo.get_job(session, tenant_id=tenant.id, job_id=job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    result_summary: ResultSummary | None = None
    if job.status == JobStatus.DONE.value:
        result_row = await repo.get_result_by_job(session, tenant_id=tenant.id, job_id=job_id)
        if result_row is not None:
            result_summary = ResultSummary(
                final_content=result_row.final_content,
                eval_score=result_row.eval_score,
                cost_usd=result_row.cost_usd,
                created_at=result_row.created_at.isoformat(),
            )

    return JobStatusResponse(job_id=job.id, status=job.status, result=result_summary)


@router.post(
    "/sync",
    response_model=CopyOutput,
    summary="Run the pipeline synchronously",
    description=(
        "Runs the full copy-generation pipeline in-request and returns the "
        "complete result.  Convenient for quick tests and small jobs.\n\n"
        "**Warning:** this will time out on long jobs if a reverse proxy or "
        "load balancer enforces a short request timeout.  Use POST /v1/copy "
        "(async) for reliable production use."
    ),
)
@limiter.limit(get_rate_limit)
async def sync_copy(
    body: CopyRequest,
    request: Request,
    tenant: Tenant = Depends(get_current_tenant),
    settings: Settings = Depends(get_settings),
) -> CopyOutput:
    try:
        pipeline = build_pipeline(settings)
        return await pipeline.run(body, skip_research=body.skip_research)
    except IncompleteBriefError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"type": "incomplete_brief", "questions": exc.questions},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline error: {exc}",
        ) from exc
