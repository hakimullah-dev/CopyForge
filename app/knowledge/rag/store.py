from __future__ import annotations

import uuid
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config import Settings, get_settings
from app.knowledge.rag.embeddings import embed_texts

# Dimensions for models we ship. Extend when a new embedding model is added.
_EMBEDDING_DIMS: dict[str, int] = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
}

_COLLECTION = "swipe_files"

# Fields stored in every point's payload — doubles as the schema contract.
_PAYLOAD_FIELDS = ("text", "content_type", "framework", "industry", "source", "notes")


class SwipeStore:
    """Qdrant-backed swipe-file store with cosine-similarity search."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = AsyncQdrantClient(url=self._settings.qdrant_url)

    # ------------------------------------------------------------------
    # Collection management
    # ------------------------------------------------------------------

    async def ensure_collection(self) -> None:
        """Create the 'swipe_files' collection if it does not already exist."""
        if await self._client.collection_exists(_COLLECTION):
            return
        dim = _EMBEDDING_DIMS.get(self._settings.embedding_model, 1536)
        await self._client.create_collection(
            collection_name=_COLLECTION,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def add_swipes(self, swipes: list[dict[str, Any]]) -> None:
        """
        Embed and upsert *swipes* into Qdrant.

        Each swipe dict must have a 'text' key; the remaining payload fields
        (content_type, framework, industry, source, notes) default to "".
        """
        if not swipes:
            return

        texts = [s["text"] for s in swipes]
        embeddings = await embed_texts(texts)

        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=emb,
                payload={field: swipe.get(field, "") for field in _PAYLOAD_FIELDS},
            )
            for emb, swipe in zip(embeddings, swipes)
        ]

        await self._client.upsert(collection_name=_COLLECTION, points=points)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def search(
        self,
        query: str,
        content_type: str | None = None,
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        """
        Return the *top_k* most similar swipes to *query*.

        When *content_type* is given the search is restricted to points whose
        payload 'content_type' field exactly matches the value.
        """
        (query_vector,) = await embed_texts([query])

        query_filter: Filter | None = None
        if content_type is not None:
            query_filter = Filter(
                must=[FieldCondition(key="content_type", match=MatchValue(value=content_type))]
            )

        results = await self._client.search(
            collection_name=_COLLECTION,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=top_k,
        )

        return [
            {**hit.payload, "score": hit.score}
            for hit in results
        ]
