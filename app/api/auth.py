"""
API-key authentication dependency for all tenant-scoped routes.

Clients must send an ``X-API-Key`` header with every request.  The raw key is
never stored — only its SHA-256 hex digest is compared against the database.
"""
from __future__ import annotations

import hashlib

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Tenant
from app.db.repository import get_tenant_by_api_key_hash
from app.db.session import get_session


def _hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


async def get_current_tenant(
    x_api_key: str | None = Header(
        default=None,
        description="API key issued at tenant registration.",
        alias="X-API-Key",
    ),
    session: AsyncSession = Depends(get_session),
) -> Tenant:
    """
    FastAPI dependency — resolves the calling tenant from the API key header.

    Raises HTTP 401 when the header is absent or the key matches no tenant.
    Using ``default=None`` so a missing header yields 401, not the default 422.
    """
    _unauth = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing API key.",
        headers={"WWW-Authenticate": "ApiKey"},
    )
    if x_api_key is None:
        raise _unauth
    tenant = await get_tenant_by_api_key_hash(session, key_hash=_hash_key(x_api_key))
    if tenant is None:
        raise _unauth
    return tenant
