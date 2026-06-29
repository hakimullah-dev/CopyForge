"""
Job runner for async copy-generation requests.

``run_copy_job`` is called by the arq worker (``app/worker.py``).  It owns the
full pipeline lifecycle for one job: pending → running → done (or failed).
Jobs are enqueued via ``request.app.state.arq_pool.enqueue_job`` in the API
layer and executed durably by the worker process.
"""
from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.agents.brief_agent import BriefAgent
from app.agents.editor_agent import EditorAgent
from app.agents.research_agent import OpenAIWebSearchProvider, ResearchAgent
from app.agents.strategist_agent import StrategistAgent
from app.agents.writer_agent import WriterAgent
from app.config import Settings
from app.core.llm_client import LLMClient
from app.db import repository as repo
from app.db.models import JobStatus
from app.orchestrator.pipeline import CopyPipeline
from app.schemas.request import CopyRequest

_log = logging.getLogger(__name__)


def build_pipeline(settings: Settings) -> CopyPipeline:
    """
    Construct a CopyPipeline wired to the given settings.

    Uses ``OpenAIWebSearchProvider`` for live web research (requires openai>=2.0).
    In tests, callers patch this function directly — no real searches run in pytest.
    """
    llm = LLMClient(settings)
    search = OpenAIWebSearchProvider(
        api_key=settings.openai_api_key.get_secret_value(),
    )
    return CopyPipeline(
        brief_agent=BriefAgent(llm),
        research_agent=ResearchAgent(llm, search),
        strategist_agent=StrategistAgent(llm),
        writer_agent=WriterAgent(llm),
        editor_agent=EditorAgent(llm),
        llm_client=llm,
    )


async def run_copy_job(
    *,
    job_id: str,
    tenant_id: str,
    request: CopyRequest,
    session_factory: async_sessionmaker,
    settings: Settings,
) -> None:
    """
    Execute the copy pipeline for *job_id* and persist the result.

    Status flow: pending → running → done.
    On any unhandled exception: → failed (error is logged; job record is updated).
    """
    async with session_factory() as session:
        await repo.update_job_status(
            session, tenant_id=tenant_id, job_id=job_id, status=JobStatus.RUNNING
        )

    try:
        pipeline = build_pipeline(settings)
        output = await pipeline.run(request, skip_research=request.skip_research)
    except Exception:
        _log.exception("Pipeline failed for job %s", job_id)
        async with session_factory() as session:
            await repo.update_job_status(
                session, tenant_id=tenant_id, job_id=job_id, status=JobStatus.FAILED
            )
        return

    async with session_factory() as session:
        await repo.save_result(session, job_id=job_id, output=output)
