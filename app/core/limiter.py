from __future__ import annotations

from fastapi import Request
from slowapi import Limiter

_rate_limit: str = "30/minute"


def _key_func(request: Request) -> str:
    return request.headers.get("X-API-Key") or "anonymous"


limiter = Limiter(key_func=_key_func)


def get_rate_limit() -> str:
    return _rate_limit
