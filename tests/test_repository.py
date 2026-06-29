"""
Repository tests against an async SQLite in-memory database.

Test DB strategy
----------------
SQLite + aiosqlite is used instead of PostgreSQL so the suite runs anywhere
without Docker or a real Postgres instance.  Behavioural parity with Postgres
matters for:
  - tenant-isolation logic (WHERE tenant_id = ?) — identical across dialects
  - JSON round-trip (stored as TEXT) — identical across dialects
  - status transitions — pure application logic, no DB-specific features

The only Postgres-specific feature NOT covered here is FK enforcement (SQLite
requires PRAGMA foreign_keys = ON and we don't enable it, so FK violations
won't be caught at DB level).  Application code never relies on DB-level FK
enforcement — it manages referential integrity through the ORM.

StaticPool is used so all async operations within a single test share the
same SQLite connection (required for in-memory databases, which are
connection-scoped in SQLite).
"""
from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.models import Base, JobStatus
from app.db.repository import (
    create_job,
    create_project,
    create_tenant,
    get_job,
    get_result_by_job,
    get_tenant,
    get_voice,
    list_jobs,
    list_voices,
    save_result,
    save_voice,
    update_job_status,
)
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Framework, Tone
from app.schemas.output import CopyDraft, CopyOutput
from app.schemas.strategy import CopyBlueprint
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
async def engine():
    """Fresh in-memory SQLite engine with all tables created."""
    eng = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session(engine) -> AsyncSession:
    """Single AsyncSession for one test function."""
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as sess:
        yield sess


@pytest.fixture
async def tenant_a(session: AsyncSession):
    return await create_tenant(session, name="Acme Corp", api_key_hash="hash_acme")


@pytest.fixture
async def tenant_b(session: AsyncSession):
    return await create_tenant(session, name="Rival Inc", api_key_hash="hash_rival")


def _sample_voice() -> BrandVoice:
    return BrandVoice(
        brand_name="Acme",
        personality_traits=["direct", "dry"],
        vocabulary_do=["ship it", "own it"],
        vocabulary_dont=["synergy", "leverage"],
        reading_level="Grade 8",
        sample_sentences=["We built this so you don't have to think about it."],
        tagline="Plan less. Ship more.",
    )


def _sample_blueprint() -> CopyBlueprint:
    return CopyBlueprint(
        chosen_framework=Framework.PAS,
        rationale="PAS fits a pain-aware audience.",
        big_idea="Vaultly saves 47 minutes a week.",
        emotional_angle="The quiet relief of a solved daily problem.",
        target_objection_to_crush="Can I trust a smaller vendor?",
        section_plan=[
            {"section": "Problem", "intent": "Feel the cost.", "key_message": "Reset chaos."},
            {"section": "CTA", "intent": "Risk-free start.", "key_message": "Start free."},
        ],
        cta_strategy="'Start free — no card' removes every barrier.",
    )


def _sample_output() -> CopyOutput:
    brief = CopyBrief(
        product_name="Vaultly",
        product_description="Password manager for solo founders.",
        target_audience="Solo founders.",
        primary_goal="Sign-ups.",
        key_benefits=["Zero setup"],
        unique_selling_points=["Flat pricing"],
        competitors=["1Password"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        is_complete=True,
        missing_fields=[],
    )
    blueprint = _sample_blueprint()
    draft = CopyDraft(
        content="[Problem]\nYou reset your Notion password three times.\n[CTA]\nStart free.",
        framework_used=Framework.PAS,
        section_breakdown={"Problem": "You reset…", "CTA": "Start free."},
        version=1,
    )
    return CopyOutput(
        final_content=draft.content,
        brief=brief,
        blueprint=blueprint,
        eval_score=None,
        versions=[draft],
    )


# ---------------------------------------------------------------------------
# Tenant CRUD
# ---------------------------------------------------------------------------


async def test_create_tenant_returns_row(session: AsyncSession):
    tenant = await create_tenant(session, name="Foo", api_key_hash="abc")
    assert tenant.id is not None
    assert tenant.name == "Foo"
    assert tenant.api_key_hash == "abc"


async def test_create_tenant_id_is_uuid_format(session: AsyncSession):
    tenant = await create_tenant(session, name="X", api_key_hash="y")
    assert len(tenant.id) == 36
    assert tenant.id.count("-") == 4


async def test_get_tenant_returns_row(session: AsyncSession, tenant_a):
    found = await get_tenant(session, tenant_id=tenant_a.id)
    assert found is not None
    assert found.id == tenant_a.id


async def test_get_tenant_missing_returns_none(session: AsyncSession):
    found = await get_tenant(session, tenant_id="00000000-0000-0000-0000-000000000000")
    assert found is None


# ---------------------------------------------------------------------------
# CopyJob — basic CRUD
# ---------------------------------------------------------------------------


async def test_create_job_returns_row(session: AsyncSession, tenant_a):
    job = await create_job(
        session,
        tenant_id=tenant_a.id,
        content_type="landing_page",
        request_json='{"raw": "write me a landing page"}',
    )
    assert job.id is not None
    assert job.tenant_id == tenant_a.id
    assert job.content_type == "landing_page"


async def test_create_job_defaults_to_pending(session: AsyncSession, tenant_a):
    job = await create_job(
        session,
        tenant_id=tenant_a.id,
        content_type="email",
        request_json="{}",
    )
    assert job.status == JobStatus.PENDING.value


async def test_create_job_with_project_id(session: AsyncSession, tenant_a):
    project = await create_project(session, tenant_id=tenant_a.id, name="Q3 Campaign")
    job = await create_job(
        session,
        tenant_id=tenant_a.id,
        content_type="ad_copy",
        request_json="{}",
        project_id=project.id,
    )
    assert job.project_id == project.id


async def test_get_job_returns_correct_row(session: AsyncSession, tenant_a):
    job = await create_job(
        session,
        tenant_id=tenant_a.id,
        content_type="proposal",
        request_json='{"raw": "proposal for client"}',
    )
    fetched = await get_job(session, tenant_id=tenant_a.id, job_id=job.id)
    assert fetched is not None
    assert fetched.id == job.id
    assert fetched.content_type == "proposal"


async def test_get_job_missing_id_returns_none(session: AsyncSession, tenant_a):
    fetched = await get_job(
        session,
        tenant_id=tenant_a.id,
        job_id="00000000-0000-0000-0000-000000000000",
    )
    assert fetched is None


async def test_list_jobs_returns_tenant_jobs(session: AsyncSession, tenant_a):
    await create_job(session, tenant_id=tenant_a.id, content_type="email", request_json="{}")
    await create_job(session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}")
    jobs = await list_jobs(session, tenant_id=tenant_a.id)
    assert len(jobs) == 2


async def test_list_jobs_ordered_newest_first(session: AsyncSession, tenant_a):
    j1 = await create_job(session, tenant_id=tenant_a.id, content_type="email", request_json="{}")
    # Backdate j1 by 1 second so j2 is guaranteed newer even under SQLite's low
    # timestamp resolution (both rows would otherwise share the same datetime).
    j1.created_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)
    await session.flush()
    j2 = await create_job(session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}")
    jobs = await list_jobs(session, tenant_id=tenant_a.id)
    ids = [j.id for j in jobs]
    assert ids.index(j2.id) < ids.index(j1.id)


async def test_list_jobs_empty_when_no_jobs(session: AsyncSession, tenant_a):
    jobs = await list_jobs(session, tenant_id=tenant_a.id)
    assert jobs == []


# ---------------------------------------------------------------------------
# Status transitions
# ---------------------------------------------------------------------------


async def test_update_job_status_to_running(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="email", request_json="{}"
    )
    updated = await update_job_status(
        session, tenant_id=tenant_a.id, job_id=job.id, status=JobStatus.RUNNING
    )
    assert updated is not None
    assert updated.status == JobStatus.RUNNING.value


async def test_update_job_status_to_failed(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="email", request_json="{}"
    )
    updated = await update_job_status(
        session, tenant_id=tenant_a.id, job_id=job.id, status=JobStatus.FAILED
    )
    assert updated.status == JobStatus.FAILED.value


async def test_update_job_status_wrong_tenant_returns_none(
    session: AsyncSession, tenant_a, tenant_b
):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="email", request_json="{}"
    )
    result = await update_job_status(
        session, tenant_id=tenant_b.id, job_id=job.id, status=JobStatus.RUNNING
    )
    assert result is None


# ---------------------------------------------------------------------------
# CopyResult persistence
# ---------------------------------------------------------------------------


async def test_save_result_creates_row(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    output = _sample_output()
    result = await save_result(session, job_id=job.id, output=output)
    assert result.id is not None
    assert result.job_id == job.id
    assert result.final_content == output.final_content


async def test_save_result_marks_job_done(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    await save_result(session, job_id=job.id, output=_sample_output())
    updated = await get_job(session, tenant_id=tenant_a.id, job_id=job.id)
    assert updated.status == JobStatus.DONE.value


async def test_save_result_stores_blueprint_json(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    output = _sample_output()
    result = await save_result(session, job_id=job.id, output=output)
    parsed = json.loads(result.blueprint_json)
    assert parsed["chosen_framework"] == Framework.PAS.value


async def test_save_result_stores_versions_json(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    result = await save_result(session, job_id=job.id, output=_sample_output())
    versions = json.loads(result.versions_json)
    assert isinstance(versions, list)
    assert len(versions) == 1


async def test_save_result_stores_cost_usd(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    result = await save_result(
        session, job_id=job.id, output=_sample_output(), cost_usd=0.042
    )
    assert abs(result.cost_usd - 0.042) < 1e-6


async def test_save_result_eval_score_none_when_not_evaluated(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    result = await save_result(session, job_id=job.id, output=_sample_output())
    assert result.eval_score is None


async def test_get_result_by_job_returns_row(session: AsyncSession, tenant_a):
    job = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    await save_result(session, job_id=job.id, output=_sample_output())
    fetched = await get_result_by_job(session, tenant_id=tenant_a.id, job_id=job.id)
    assert fetched is not None
    assert fetched.job_id == job.id


async def test_get_result_by_job_missing_returns_none(session: AsyncSession, tenant_a):
    fetched = await get_result_by_job(
        session,
        tenant_id=tenant_a.id,
        job_id="00000000-0000-0000-0000-000000000000",
    )
    assert fetched is None


# ---------------------------------------------------------------------------
# Brand Voice CRUD
# ---------------------------------------------------------------------------


async def test_save_voice_returns_row(session: AsyncSession, tenant_a):
    row = await save_voice(
        session, tenant_id=tenant_a.id, name="Acme Voice", voice=_sample_voice()
    )
    assert row.id is not None
    assert row.tenant_id == tenant_a.id
    assert row.name == "Acme Voice"


async def test_get_voice_returns_brand_voice(session: AsyncSession, tenant_a):
    row = await save_voice(
        session, tenant_id=tenant_a.id, name="Acme Voice", voice=_sample_voice()
    )
    voice = await get_voice(session, tenant_id=tenant_a.id, voice_id=row.id)
    assert voice is not None
    assert isinstance(voice, BrandVoice)
    assert voice.brand_name == "Acme"


async def test_get_voice_round_trips_all_fields(session: AsyncSession, tenant_a):
    original = _sample_voice()
    row = await save_voice(session, tenant_id=tenant_a.id, name="Voice", voice=original)
    retrieved = await get_voice(session, tenant_id=tenant_a.id, voice_id=row.id)
    assert retrieved.personality_traits == original.personality_traits
    assert retrieved.vocabulary_do == original.vocabulary_do
    assert retrieved.vocabulary_dont == original.vocabulary_dont
    assert retrieved.tagline == original.tagline


async def test_get_voice_missing_returns_none(session: AsyncSession, tenant_a):
    result = await get_voice(
        session,
        tenant_id=tenant_a.id,
        voice_id="00000000-0000-0000-0000-000000000000",
    )
    assert result is None


async def test_list_voices_returns_metadata(session: AsyncSession, tenant_a):
    await save_voice(session, tenant_id=tenant_a.id, name="V1", voice=_sample_voice())
    await save_voice(session, tenant_id=tenant_a.id, name="V2", voice=_sample_voice())
    voices = await list_voices(session, tenant_id=tenant_a.id)
    assert len(voices) == 2
    for v in voices:
        assert "id" in v
        assert "name" in v
        assert "created_at" in v


async def test_list_voices_empty_when_none(session: AsyncSession, tenant_a):
    voices = await list_voices(session, tenant_id=tenant_a.id)
    assert voices == []


# ---------------------------------------------------------------------------
# TENANT ISOLATION — the critical safety tests
# ---------------------------------------------------------------------------


async def test_isolation_get_job_tenant_b_cannot_read_tenant_a_job(
    session: AsyncSession, tenant_a, tenant_b
):
    """
    Tenant B must receive None when querying Tenant A's job ID.

    This is the primary tenant-isolation assertion for jobs.  The WHERE
    clause in get_job() must include tenant_id — this test will catch any
    accidental removal of that filter.
    """
    job = await create_job(
        session,
        tenant_id=tenant_a.id,
        content_type="landing_page",
        request_json='{"raw": "secret copy brief"}',
    )
    # Tenant B tries to read Tenant A's job using the known job_id
    result = await get_job(session, tenant_id=tenant_b.id, job_id=job.id)
    assert result is None, "Tenant B must not be able to read Tenant A's job"


async def test_isolation_list_jobs_tenant_b_sees_no_tenant_a_jobs(
    session: AsyncSession, tenant_a, tenant_b
):
    """
    list_jobs(tenant_b) must not include any of Tenant A's jobs.

    Three jobs are created: two for Tenant A, one for Tenant B.
    Only the Tenant B job should appear in Tenant B's list.
    """
    job_a1 = await create_job(
        session, tenant_id=tenant_a.id, content_type="email", request_json="{}"
    )
    job_a2 = await create_job(
        session, tenant_id=tenant_a.id, content_type="proposal", request_json="{}"
    )
    job_b = await create_job(
        session, tenant_id=tenant_b.id, content_type="ad_copy", request_json="{}"
    )

    jobs_b = await list_jobs(session, tenant_id=tenant_b.id)
    ids_b = {j.id for j in jobs_b}

    assert job_b.id in ids_b, "Tenant B's own job must appear in its list"
    assert job_a1.id not in ids_b, "Tenant A's job_a1 must NOT appear in Tenant B's list"
    assert job_a2.id not in ids_b, "Tenant A's job_a2 must NOT appear in Tenant B's list"


async def test_isolation_list_jobs_tenant_a_sees_only_own_jobs(
    session: AsyncSession, tenant_a, tenant_b
):
    job_a = await create_job(
        session, tenant_id=tenant_a.id, content_type="email", request_json="{}"
    )
    job_b = await create_job(
        session, tenant_id=tenant_b.id, content_type="email", request_json="{}"
    )
    jobs_a = await list_jobs(session, tenant_id=tenant_a.id)
    ids_a = {j.id for j in jobs_a}

    assert job_a.id in ids_a
    assert job_b.id not in ids_a


async def test_isolation_get_voice_tenant_b_cannot_read_tenant_a_voice(
    session: AsyncSession, tenant_a, tenant_b
):
    """
    Tenant B must receive None when querying Tenant A's brand voice.

    The WHERE clause in get_voice() must include tenant_id.
    """
    row = await save_voice(
        session,
        tenant_id=tenant_a.id,
        name="Acme Voice",
        voice=_sample_voice(),
    )
    # Tenant B tries to read Tenant A's voice using the known voice_id
    result = await get_voice(session, tenant_id=tenant_b.id, voice_id=row.id)
    assert result is None, "Tenant B must not be able to read Tenant A's brand voice"


async def test_isolation_list_voices_tenant_b_sees_no_tenant_a_voices(
    session: AsyncSession, tenant_a, tenant_b
):
    await save_voice(session, tenant_id=tenant_a.id, name="Acme V1", voice=_sample_voice())
    await save_voice(session, tenant_id=tenant_a.id, name="Acme V2", voice=_sample_voice())
    b_row = await save_voice(session, tenant_id=tenant_b.id, name="Rival Voice", voice=_sample_voice())

    voices_b = await list_voices(session, tenant_id=tenant_b.id)
    ids_b = {v["id"] for v in voices_b}

    assert b_row.id in ids_b
    # Tenant A's voices must not appear
    assert len(ids_b) == 1, "Tenant B's voice list must contain exactly its own entry"


async def test_isolation_get_result_tenant_b_cannot_read_tenant_a_result(
    session: AsyncSession, tenant_a, tenant_b
):
    """
    get_result_by_job() joins through CopyJob to verify tenant ownership.

    Even if Tenant B knows Tenant A's job_id, the result must not be returned.
    """
    job_a = await create_job(
        session, tenant_id=tenant_a.id, content_type="landing_page", request_json="{}"
    )
    await save_result(session, job_id=job_a.id, output=_sample_output())

    result = await get_result_by_job(
        session, tenant_id=tenant_b.id, job_id=job_a.id
    )
    assert result is None, "Tenant B must not be able to read Tenant A's copy result"


async def test_isolation_update_status_tenant_b_cannot_update_tenant_a_job(
    session: AsyncSession, tenant_a, tenant_b
):
    job_a = await create_job(
        session, tenant_id=tenant_a.id, content_type="email", request_json="{}"
    )
    # Tenant B attempts to transition Tenant A's job
    updated = await update_job_status(
        session, tenant_id=tenant_b.id, job_id=job_a.id, status=JobStatus.FAILED
    )
    assert updated is None, "Tenant B must not be able to update Tenant A's job status"

    # Confirm the job's status is still pending
    job = await get_job(session, tenant_id=tenant_a.id, job_id=job_a.id)
    assert job.status == JobStatus.PENDING.value, "Tenant A's job status must be unchanged"


# ---------------------------------------------------------------------------
# JobStatus enum sanity
# ---------------------------------------------------------------------------


def test_job_status_values():
    assert JobStatus.PENDING.value == "pending"
    assert JobStatus.RUNNING.value == "running"
    assert JobStatus.DONE.value == "done"
    assert JobStatus.FAILED.value == "failed"


def test_job_status_is_str_enum():
    assert isinstance(JobStatus.PENDING, str)
    assert JobStatus.PENDING == "pending"
