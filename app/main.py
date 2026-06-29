import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

import app.core.limiter as _limiter_mod
from app.api.v1.copy import router as copy_router
from app.api.v1.generate import router as generate_router
from app.api.v1.voices import router as voices_router
from app.config import get_settings
from app.core.limiter import limiter
from app.logging_conf import configure_logging

_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging()
    settings = get_settings()
    _limiter_mod._rate_limit = settings.rate_limit
    # arq pool — skip creation if a mock was pre-injected (e.g. in tests).
    if not hasattr(app.state, "arq_pool"):
        try:
            from arq import create_pool
            from arq.connections import RedisSettings

            app.state.arq_pool = await create_pool(
                RedisSettings.from_dsn(settings.redis_url)
            )
        except Exception:
            import logging as _logging

            _logging.getLogger(__name__).warning(
                "Redis unavailable (%s) — arq pool not created. "
                "POST /v1/copy (async jobs) disabled; use /v1/copy/sync or /api/v1/generate.",
                settings.redis_url,
            )
            app.state.arq_pool = None
    yield
    pool = getattr(app.state, "arq_pool", None)
    if pool is not None:
        await pool.aclose()


app = FastAPI(
    title="CopyForge",
    description="Multi-agent AI copywriting system",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Legacy endpoint — kept for backward compatibility.
app.include_router(generate_router)

# v1 tenant-scoped API.
app.include_router(copy_router)
app.include_router(voices_router)


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {
        "status": "ok",
        "service": "copyforge",
        "version": app.version,
        "uptime_seconds": round(time.time() - _start_time, 1),
    }
