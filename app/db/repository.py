"""
Typed repository layer for CopyForge.

Design rules enforced here:
  - Every read function accepts tenant_id and filters by it — NEVER omit this filter.
  - No function returns rows from more than one tenant.
  - Cross-tenant joins (e.g. CopyResult accessed through CopyJob) verify the
    owning job's tenant_id before returning data.
  - All mutating functions call session.commit() before returning; callers that
    need transactional grouping should manage their own savepoints.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BrandVoiceRow, CopyJob, CopyResult, JobStatus, Project, Tenant
from app.schemas.output import CopyOutput
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Tenants
# ---------------------------------------------------------------------------


async def create_tenant(
    session: AsyncSession,
    *,
    name: str,
    api_key_hash: str,
) -> Tenant:
    """Create and persist a new Tenant row."""
    tenant = Tenant(name=name, api_key_hash=api_key_hash)
    session.add(tenant)
    await session.commit()
    await session.refresh(tenant)
    return tenant


async def get_tenant(session: AsyncSession, *, tenant_id: str) -> Tenant | None:
    result = await session.execute(
        select(Tenant).where(Tenant.id == tenant_id)
    )
    return result.scalar_one_or_none()


async def get_tenant_by_api_key_hash(
    session: AsyncSession,
    *,
    key_hash: str,
) -> Tenant | None:
    """Look up a Tenant by its hashed API key (used by the auth dependency)."""
    result = await session.execute(
        select(Tenant).where(Tenant.api_key_hash == key_hash)
    )
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


async def create_project(
    session: AsyncSession,
    *,
    tenant_id: str,
    name: str,
) -> Project:
    project = Project(tenant_id=tenant_id, name=name)
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return project


# ---------------------------------------------------------------------------
# CopyJobs
# ---------------------------------------------------------------------------


async def create_job(
    session: AsyncSession,
    *,
    tenant_id: str,
    content_type: str,
    request_json: str,
    project_id: str | None = None,
) -> CopyJob:
    """Insert a new CopyJob in PENDING status and return it."""
    job = CopyJob(
        tenant_id=tenant_id,
        content_type=content_type,
        status=JobStatus.PENDING.value,
        request_json=request_json,
        project_id=project_id,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


async def get_job(
    session: AsyncSession,
    *,
    tenant_id: str,
    job_id: str,
) -> CopyJob | None:
    """
    Fetch a CopyJob by ID, scoped to *tenant_id*.

    Returns None when the job does not exist OR belongs to a different tenant.
    This is the primary tenant-isolation guard for job reads.
    """
    result = await session.execute(
        select(CopyJob).where(
            CopyJob.id == job_id,
            CopyJob.tenant_id == tenant_id,  # isolation filter — never remove
        )
    )
    return result.scalar_one_or_none()


async def update_job_status(
    session: AsyncSession,
    *,
    tenant_id: str,
    job_id: str,
    status: JobStatus,
) -> CopyJob | None:
    """
    Update the status of a CopyJob, enforcing tenant ownership.

    Returns the updated row, or None when the job isn't found for this tenant.
    """
    job = await get_job(session, tenant_id=tenant_id, job_id=job_id)
    if job is None:
        return None
    job.status = status.value
    await session.commit()
    await session.refresh(job)
    return job


async def list_jobs(
    session: AsyncSession,
    *,
    tenant_id: str,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[CopyJob]:
    """
    Return jobs for *tenant_id* ordered by created_at descending.

    The tenant_id filter is mandatory — this function cannot be called without
    it, making accidental cross-tenant leakage impossible at the call site.
    """
    query = (
        select(CopyJob)
        .where(CopyJob.tenant_id == tenant_id)  # isolation filter
        .order_by(CopyJob.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if status is not None:
        query = query.where(CopyJob.status == status)
    result = await session.execute(query)
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# CopyResults
# ---------------------------------------------------------------------------


async def save_result(
    session: AsyncSession,
    *,
    job_id: str,
    output: CopyOutput,
    cost_usd: float | None = None,
) -> CopyResult:
    """
    Persist a CopyOutput against *job_id* and mark the job as DONE.

    Serialises blueprint and versions to JSON; stores the numeric overall
    eval score (or None when evaluation was skipped).
    """
    blueprint_json = output.blueprint.model_dump_json()
    versions_json = json.dumps([v.model_dump() for v in output.versions], default=str)
    eval_score = output.eval_score.overall if output.eval_score else None

    result_row = CopyResult(
        job_id=job_id,
        final_content=output.final_content,
        blueprint_json=blueprint_json,
        eval_score=eval_score,
        versions_json=versions_json,
        cost_usd=cost_usd,
    )
    session.add(result_row)

    # Flip job to DONE in the same transaction.
    job = await session.get(CopyJob, job_id)
    if job is not None:
        job.status = JobStatus.DONE.value

    await session.commit()
    await session.refresh(result_row)
    return result_row


async def get_result_by_job(
    session: AsyncSession,
    *,
    tenant_id: str,
    job_id: str,
) -> CopyResult | None:
    """
    Fetch the CopyResult for *job_id*, verifying *tenant_id* ownership.

    The join through CopyJob enforces isolation — a tenant cannot retrieve
    another tenant's result even if they know the result's job_id.
    """
    result = await session.execute(
        select(CopyResult)
        .join(CopyJob, CopyResult.job_id == CopyJob.id)
        .where(
            CopyResult.job_id == job_id,
            CopyJob.tenant_id == tenant_id,  # isolation filter
        )
    )
    return result.scalar_one_or_none()


# ---------------------------------------------------------------------------
# Brand Voices
# ---------------------------------------------------------------------------


async def save_voice(
    session: AsyncSession,
    *,
    tenant_id: str,
    name: str,
    voice: BrandVoice,
) -> BrandVoiceRow:
    """
    Persist a BrandVoice profile for *tenant_id* and return the DB row.

    The full BrandVoice Pydantic model is stored as JSON in profile_json.
    """
    row = BrandVoiceRow(
        tenant_id=tenant_id,
        name=name,
        profile_json=voice.model_dump_json(),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def get_voice(
    session: AsyncSession,
    *,
    tenant_id: str,
    voice_id: str,
) -> BrandVoice | None:
    """
    Load a BrandVoice by ID, scoped to *tenant_id*.

    Returns None when the voice does not exist OR belongs to a different tenant.
    """
    result = await session.execute(
        select(BrandVoiceRow).where(
            BrandVoiceRow.id == voice_id,
            BrandVoiceRow.tenant_id == tenant_id,  # isolation filter
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        return None
    return BrandVoice.model_validate_json(row.profile_json)


async def list_voices(
    session: AsyncSession,
    *,
    tenant_id: str,
) -> list[dict]:
    """
    Return metadata (id, name, created_at) for all voices owned by *tenant_id*.

    Profile JSON is excluded to keep the response compact.
    """
    result = await session.execute(
        select(BrandVoiceRow)
        .where(BrandVoiceRow.tenant_id == tenant_id)
        .order_by(BrandVoiceRow.created_at.desc())
    )
    rows = result.scalars().all()
    return [
        {"id": r.id, "name": r.name, "created_at": r.created_at.isoformat()}
        for r in rows
    ]
