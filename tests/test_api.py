"""
API layer tests.

Uses httpx.AsyncClient + ASGITransport so all async code runs in the same
event loop as the test.  The arq pool is pre-injected as an AsyncMock via
app.state so the lifespan skips the real Redis connection.
"""
from __future__ import annotations

import hashlib
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.jobs import run_copy_job
from app.config import Settings, get_settings
from app.db import repository as repo
from app.db.models import Base
from app.db.session import get_session, get_session_factory
from app.main import app
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Framework, Tone
from app.schemas.output import CopyDraft, CopyOutput
from app.schemas.request import CopyRequest
from app.schemas.strategy import CopyBlueprint

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_KEY_A = "tenant-a-secret-key"
_HASH_A = hashlib.sha256(_KEY_A.encode()).hexdigest()

_KEY_B = "tenant-b-secret-key"
_HASH_B = hashlib.sha256(_KEY_B.encode()).hexdigest()

_HEADERS_A = {"X-API-Key": _KEY_A}
_HEADERS_B = {"X-API-Key": _KEY_B}

_COPY_BODY = {"raw_user_input": "Write a landing page for CopyForge.", "content_type": "landing_page"}


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------


def _make_copy_output() -> CopyOutput:
    brief = CopyBrief(
        product_name="CopyForge",
        product_description="AI copywriting platform.",
        target_audience="Marketers",
        primary_goal="Drive sign-ups",
        key_benefits=["Fast", "Smart"],
        unique_selling_points=["Multi-agent"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.PROFESSIONAL,
        is_complete=True,
    )
    blueprint = CopyBlueprint(
        chosen_framework=Framework.PAS,
        rationale="PAS works for problem-aware audiences.",
        big_idea="The fastest AI copy tool.",
        emotional_angle="Fear of wasted time.",
        target_objection_to_crush="Is it reliable?",
        section_plan=[],
        cta_strategy="Direct CTA to sign-up page.",
    )
    draft = CopyDraft(
        content="[Problem] You waste hours writing copy...",
        framework_used=Framework.PAS,
        section_breakdown={"Problem": "You waste hours writing copy..."},
        version=1,
    )
    return CopyOutput(
        final_content="Stop wasting hours. CopyForge writes it for you.",
        brief=brief,
        blueprint=blueprint,
        versions=[draft],
    )


def _mock_pipeline() -> MagicMock:
    pipeline = MagicMock()
    pipeline.run = AsyncMock(return_value=_make_copy_output())
    return pipeline


# ---------------------------------------------------------------------------
# Database fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
async def engine():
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
async def session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@pytest.fixture
async def tenant_a(session_factory):
    async with session_factory() as session:
        t = await repo.create_tenant(session, name="Tenant A", api_key_hash=_HASH_A)
    return t


@pytest.fixture
async def tenant_b(session_factory):
    async with session_factory() as session:
        t = await repo.create_tenant(session, name="Tenant B", api_key_hash=_HASH_B)
    return t


# ---------------------------------------------------------------------------
# HTTP client fixture — overrides DB dependencies so routes use SQLite
# ---------------------------------------------------------------------------


def _fake_settings() -> Settings:
    """Minimal Settings that satisfies the type without hitting a real API."""
    return Settings(openai_api_key="sk-test-not-real")  # type: ignore[call-arg]


@pytest.fixture
async def client(session_factory, tenant_a) -> AsyncGenerator[AsyncClient, None]:
    """AsyncClient wired to the test SQLite DB. Tenant A is pre-created.

    The arq pool is pre-injected as an AsyncMock on app.state so the lifespan
    skips the real Redis connection.  All enqueue_job calls are captured on
    the mock and can be inspected in tests.
    """
    # Inject mock arq pool BEFORE the lifespan runs (AsyncClient.__aenter__)
    # so the lifespan's hasattr guard skips Redis connection.
    mock_arq_pool = AsyncMock()
    app.state.arq_pool = mock_arq_pool

    async def _override_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as s:
            yield s

    def _override_factory() -> async_sessionmaker[AsyncSession]:
        return session_factory

    app.dependency_overrides[get_session] = _override_session
    app.dependency_overrides[get_session_factory] = _override_factory
    app.dependency_overrides[get_settings] = _fake_settings

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        c.mock_arq_pool = mock_arq_pool  # expose for assertions in tests
        yield c

    app.dependency_overrides.clear()
    # Clean up app.state so subsequent tests start fresh.
    try:
        del app.state.arq_pool
    except AttributeError:
        pass


# ---------------------------------------------------------------------------
# Auth tests
# ---------------------------------------------------------------------------


async def test_missing_api_key_returns_401(client):
    resp = await client.post("/v1/copy", json=_COPY_BODY)
    assert resp.status_code == 401


async def test_bad_api_key_returns_401(client):
    resp = await client.post("/v1/copy", headers={"X-API-Key": "wrong"}, json=_COPY_BODY)
    assert resp.status_code == 401


async def test_valid_key_does_not_return_401(client):
    # The async endpoint just creates a DB record and enqueues — no LLM involved.
    resp = await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)
    assert resp.status_code != 401


# ---------------------------------------------------------------------------
# POST /v1/copy — async job submission
# ---------------------------------------------------------------------------


async def test_post_copy_returns_202_with_job_id(client):
    resp = await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)

    assert resp.status_code == 202
    data = resp.json()
    assert "job_id" in data
    assert data["status"] == "pending"


async def test_post_copy_enqueues_arq_job(client):
    """POST /v1/copy enqueues the job via arq; the job stays pending until the worker runs."""
    resp = await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)

    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    assert resp.json()["status"] == "pending"

    # Verify the arq pool received an enqueue_job call with the correct function name.
    client.mock_arq_pool.enqueue_job.assert_called_once()
    call_args = client.mock_arq_pool.enqueue_job.call_args
    assert call_args.args[0] == "execute_copy_job"
    assert call_args.kwargs["job_id"] == job_id
    assert call_args.kwargs["tenant_id"] is not None


# ---------------------------------------------------------------------------
# GET /v1/copy — job list
# ---------------------------------------------------------------------------


async def test_list_jobs_returns_empty_initially(client):
    resp = await client.get("/v1/copy", headers=_HEADERS_A)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_list_jobs_returns_submitted_jobs(client):
    await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)
    await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)

    resp = await client.get("/v1/copy", headers=_HEADERS_A)
    assert resp.status_code == 200
    jobs = resp.json()
    assert len(jobs) == 2
    assert jobs[0]["status"] == "pending"
    assert "job_id" in jobs[0]
    assert "content_type" in jobs[0]
    assert "created_at" in jobs[0]


async def test_list_jobs_tenant_isolation(client, session_factory, tenant_b):
    await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)

    resp = await client.get("/v1/copy", headers=_HEADERS_B)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_list_jobs_status_filter(client):
    await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)

    resp = await client.get("/v1/copy?status=pending", headers=_HEADERS_A)
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    resp = await client.get("/v1/copy?status=done", headers=_HEADERS_A)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_list_jobs_limit_offset(client):
    for _ in range(3):
        await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)

    resp = await client.get("/v1/copy?limit=2&offset=0", headers=_HEADERS_A)
    assert len(resp.json()) == 2

    resp = await client.get("/v1/copy?limit=2&offset=2", headers=_HEADERS_A)
    assert len(resp.json()) == 1


# ---------------------------------------------------------------------------
# GET /v1/copy/{job_id}
# ---------------------------------------------------------------------------


async def test_get_pending_job_returns_no_result(client):
    # With arq, jobs are enqueued to Redis and stay 'pending' until the
    # worker picks them up — no in-process execution during the test.
    post = await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)
    job_id = post.json()["job_id"]

    get = await client.get(f"/v1/copy/{job_id}", headers=_HEADERS_A)
    assert get.status_code == 200
    data = get.json()
    assert data["status"] == "pending"
    assert data["result"] is None


async def test_get_nonexistent_job_returns_404(client):
    resp = await client.get("/v1/copy/does-not-exist", headers=_HEADERS_A)
    assert resp.status_code == 404


async def test_cross_tenant_get_returns_404(client, session_factory, tenant_b):
    """Tenant B cannot read Tenant A's job even when they know the job_id."""
    post = await client.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)
    job_id = post.json()["job_id"]

    # GET with Tenant B's key — tenant_b fixture ensures B exists in the DB.
    get = await client.get(f"/v1/copy/{job_id}", headers=_HEADERS_B)
    assert get.status_code == 404


# ---------------------------------------------------------------------------
# POST /v1/copy/sync
# ---------------------------------------------------------------------------


async def test_sync_copy_returns_full_output(client):
    # Sync endpoint calls build_pipeline via copy.py's local name, not jobs.build_pipeline.
    with patch("app.api.v1.copy.build_pipeline", return_value=_mock_pipeline()):
        resp = await client.post("/v1/copy/sync", headers=_HEADERS_A, json=_COPY_BODY)

    assert resp.status_code == 200
    data = resp.json()
    assert data["final_content"] == "Stop wasting hours. CopyForge writes it for you."
    assert "brief" in data
    assert "blueprint" in data
    assert "versions" in data


# ---------------------------------------------------------------------------
# POST /v1/voices + GET /v1/voices
# ---------------------------------------------------------------------------


async def test_create_voice_direct(client):
    voice_payload = {
        "name": "Brand Alpha",
        "brand_name": "Alpha Corp",
        "voice": {
            "brand_name": "Alpha Corp",
            "personality_traits": ["bold", "direct"],
            "vocabulary_do": ["innovate", "lead"],
            "vocabulary_dont": ["synergy", "leverage"],
            "reading_level": "Grade 10",
            "sample_sentences": ["We build the future."],
            "tagline": "Lead. Don't follow.",
        },
    }
    resp = await client.post("/v1/voices", headers=_HEADERS_A, json=voice_payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Brand Alpha"
    assert "id" in data
    assert "created_at" in data


async def test_list_voices_returns_tenant_voices(client):
    voice_payload = {
        "name": "Test Voice",
        "brand_name": "Test Brand",
        "voice": {
            "brand_name": "Test Brand",
            "personality_traits": ["friendly"],
            "vocabulary_do": ["help"],
            "vocabulary_dont": ["fail"],
            "reading_level": "Grade 8",
            "sample_sentences": ["We help you succeed."],
        },
    }
    await client.post("/v1/voices", headers=_HEADERS_A, json=voice_payload)

    resp = await client.get("/v1/voices", headers=_HEADERS_A)
    assert resp.status_code == 200
    voices = resp.json()
    assert isinstance(voices, list)
    assert len(voices) >= 1
    assert voices[0]["name"] == "Test Voice"


async def test_list_voices_tenant_isolation(client, session_factory, tenant_b):
    """Voices created by Tenant A are invisible to Tenant B."""
    voice_payload = {
        "name": "A's Voice",
        "brand_name": "Brand A",
        "voice": {
            "brand_name": "Brand A",
            "personality_traits": ["bold"],
            "vocabulary_do": ["win"],
            "vocabulary_dont": ["lose"],
            "reading_level": "Grade 9",
            "sample_sentences": ["We win."],
        },
    }
    await client.post("/v1/voices", headers=_HEADERS_A, json=voice_payload)

    resp = await client.get("/v1/voices", headers=_HEADERS_B)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_create_voice_missing_both_returns_422(client):
    payload = {"name": "Bad Voice", "brand_name": "Bad Brand"}
    resp = await client.post("/v1/voices", headers=_HEADERS_A, json=payload)
    assert resp.status_code == 422


async def test_create_voice_both_provided_returns_422(client):
    payload = {
        "name": "Bad Voice",
        "brand_name": "Bad Brand",
        "sample_copy": "some copy",
        "voice": {
            "brand_name": "Bad Brand",
            "personality_traits": [],
            "vocabulary_do": [],
            "vocabulary_dont": [],
            "reading_level": "Grade 8",
            "sample_sentences": [],
        },
    }
    resp = await client.post("/v1/voices", headers=_HEADERS_A, json=payload)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------


async def test_rate_limit_blocks_excess_requests(session_factory, tenant_a):
    """Tenant exceeding the per-minute limit gets a 429."""
    from slowapi import Limiter

    import app.core.limiter as limiter_mod
    from app.core.limiter import _key_func

    original_limit = limiter_mod._rate_limit
    try:
        limiter_mod._rate_limit = "2/minute"
        # Use a fresh limiter instance so the counter starts at 0.
        fresh_limiter = Limiter(key_func=_key_func)
        app.state.limiter = fresh_limiter

        mock_arq_pool = AsyncMock()
        app.state.arq_pool = mock_arq_pool

        async def _override_session() -> AsyncGenerator[AsyncSession, None]:
            async with session_factory() as s:
                yield s

        app.dependency_overrides[get_session] = _override_session
        app.dependency_overrides[get_settings] = _fake_settings

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            statuses = []
            for _ in range(3):
                r = await c.post("/v1/copy", headers=_HEADERS_A, json=_COPY_BODY)
                statuses.append(r.status_code)
    finally:
        limiter_mod._rate_limit = original_limit
        from app.core.limiter import limiter as original_limiter
        app.state.limiter = original_limiter
        app.dependency_overrides.clear()
        try:
            del app.state.arq_pool
        except AttributeError:
            pass

    assert 202 in statuses, "At least one request should succeed"
    assert 429 in statuses, "Excess requests should be rate-limited"


# ---------------------------------------------------------------------------
# OpenAPI docs
# ---------------------------------------------------------------------------


async def test_openapi_docs_render(client):
    resp = await client.get("/docs")
    assert resp.status_code == 200


async def test_openapi_json_contains_v1_routes(client):
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    assert "/v1/copy" in paths
    assert "/v1/voices" in paths


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


async def test_health_endpoint(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "copyforge"


# ---------------------------------------------------------------------------
# skip_research propagation — sync endpoint
# ---------------------------------------------------------------------------


async def test_sync_default_request_passes_skip_research_false(client):
    """CopyRequest with no skip_research override → pipeline.run called with skip_research=False."""
    mock = _mock_pipeline()
    with patch("app.api.v1.copy.build_pipeline", return_value=mock):
        resp = await client.post("/v1/copy/sync", headers=_HEADERS_A, json=_COPY_BODY)

    assert resp.status_code == 200
    mock.run.assert_called_once()
    assert mock.run.call_args.kwargs["skip_research"] is False


async def test_sync_skip_research_true_is_honoured(client):
    """CopyRequest with skip_research=True → pipeline.run called with skip_research=True."""
    mock = _mock_pipeline()
    body = {**_COPY_BODY, "skip_research": True}
    with patch("app.api.v1.copy.build_pipeline", return_value=mock):
        resp = await client.post("/v1/copy/sync", headers=_HEADERS_A, json=body)

    assert resp.status_code == 200
    mock.run.assert_called_once()
    assert mock.run.call_args.kwargs["skip_research"] is True


# ---------------------------------------------------------------------------
# skip_research propagation — arq worker (run_copy_job)
# ---------------------------------------------------------------------------


async def test_worker_default_request_passes_skip_research_false(session_factory):
    """run_copy_job with default CopyRequest → pipeline.run called with skip_research=False."""
    mock = _mock_pipeline()
    request = CopyRequest(
        raw_user_input="Write a landing page for CopyForge.",
        content_type=ContentType.LANDING_PAGE,
    )
    async with session_factory() as s:
        tenant = await repo.create_tenant(
            s, name="Worker Test A", api_key_hash="aa" * 32
        )
        job = await repo.create_job(
            s,
            tenant_id=tenant.id,
            content_type=request.content_type.value,
            request_json=request.model_dump_json(),
        )

    with patch("app.api.jobs.build_pipeline", return_value=mock):
        await run_copy_job(
            job_id=job.id,
            tenant_id=tenant.id,
            request=request,
            session_factory=session_factory,
            settings=Settings(openai_api_key="sk-test-not-real"),  # type: ignore[call-arg]
        )

    mock.run.assert_called_once()
    assert mock.run.call_args.kwargs["skip_research"] is False


async def test_worker_skip_research_true_is_honoured(session_factory):
    """run_copy_job with skip_research=True → pipeline.run called with skip_research=True."""
    mock = _mock_pipeline()
    request = CopyRequest(
        raw_user_input="Write a landing page for CopyForge.",
        content_type=ContentType.LANDING_PAGE,
        skip_research=True,
    )
    async with session_factory() as s:
        tenant = await repo.create_tenant(
            s, name="Worker Test B", api_key_hash="bb" * 32
        )
        job = await repo.create_job(
            s,
            tenant_id=tenant.id,
            content_type=request.content_type.value,
            request_json=request.model_dump_json(),
        )

    with patch("app.api.jobs.build_pipeline", return_value=mock):
        await run_copy_job(
            job_id=job.id,
            tenant_id=tenant.id,
            request=request,
            session_factory=session_factory,
            settings=Settings(openai_api_key="sk-test-not-real"),  # type: ignore[call-arg]
        )

    mock.run.assert_called_once()
    assert mock.run.call_args.kwargs["skip_research"] is True
