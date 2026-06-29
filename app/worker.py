"""
arq worker — durable background processing for copy-generation jobs.

Run with:
    python -m arq app.worker.WorkerSettings

The worker reads REDIS_URL from the environment (via app.config.Settings).
On startup it wires the database session factory so job execution has full
DB access without going through the HTTP layer.
"""
from __future__ import annotations

import logging
import os

from arq.connections import RedisSettings

from app.api.jobs import run_copy_job
from app.config import get_settings
from app.db.session import make_session_factory
from app.schemas.request import CopyRequest

_log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifecycle hooks
# ---------------------------------------------------------------------------


async def startup(ctx: dict) -> None:
    settings = get_settings()
    ctx["settings"] = settings
    ctx["session_factory"] = make_session_factory(str(settings.database_url))
    _log.info("arq worker started")


async def shutdown(ctx: dict) -> None:
    _log.info("arq worker stopping")


# ---------------------------------------------------------------------------
# Job functions
# ---------------------------------------------------------------------------


async def execute_copy_job(
    ctx: dict,
    *,
    job_id: str,
    tenant_id: str,
    request_dict: dict,
) -> None:
    """
    Durable entry-point for copy-generation jobs.

    arq calls this with the serialised job payload.  It reconstructs the
    CopyRequest and delegates to ``run_copy_job`` which owns the full
    pending → running → done/failed lifecycle.
    """
    settings = ctx["settings"]
    session_factory = ctx["session_factory"]
    request = CopyRequest(**request_dict)
    await run_copy_job(
        job_id=job_id,
        tenant_id=tenant_id,
        request=request,
        session_factory=session_factory,
        settings=settings,
    )


# ---------------------------------------------------------------------------
# Worker configuration
# ---------------------------------------------------------------------------


class WorkerSettings:
    """arq WorkerSettings — read by ``python -m arq app.worker.WorkerSettings``."""

    # redis_settings is resolved at class-definition time from REDIS_URL so the
    # worker can be configured entirely via environment variables.
    redis_settings = RedisSettings.from_dsn(
        os.environ.get("REDIS_URL", "redis://localhost:6379")
    )

    functions = [execute_copy_job]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 10
    job_timeout = 300  # 5 minutes — matches GUNICORN_TIMEOUT
    keep_result = 3600  # retain arq result metadata for 1 hour
