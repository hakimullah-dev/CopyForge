from __future__ import annotations

from openai import AsyncOpenAI

from app.config import get_settings

# Texts per API request — well within OpenAI's per-request limits
_BATCH_SIZE = 100


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed *texts* using the configured OpenAI embedding model.

    Requests are batched so large lists don't hit per-request token limits.
    Returns embeddings in the same order as the input.
    """
    if not texts:
        return []

    settings = get_settings()
    client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
    model = settings.embedding_model

    all_embeddings: list[list[float]] = []

    for batch_start in range(0, len(texts), _BATCH_SIZE):
        batch = texts[batch_start : batch_start + _BATCH_SIZE]
        response = await client.embeddings.create(model=model, input=batch)
        # The API guarantees ordering by index; sort defensively anyway.
        ordered = sorted(response.data, key=lambda item: item.index)
        all_embeddings.extend(item.embedding for item in ordered)

    return all_embeddings
