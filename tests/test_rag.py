"""
Unit tests for the swipe-file RAG system.

No live Qdrant server or OpenAI API key is required:
  - AsyncQdrantClient is replaced by a MagicMock/AsyncMock.
  - embed_texts is replaced by a fixture that returns fixed 1536-dim vectors.

Integration smoke tests (marked `qdrant`) are skipped automatically unless
QDRANT_URL is reachable — they never run in CI without an explicit service.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

VECTOR_DIM = 1536
FAKE_VECTOR = [0.1] * VECTOR_DIM


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    from app.config import get_settings
    return get_settings()


@pytest.fixture
def mock_qdrant():
    """Patch AsyncQdrantClient for the duration of the test."""
    with patch("app.knowledge.rag.store.AsyncQdrantClient") as mock_cls:
        client = AsyncMock()
        mock_cls.return_value = client
        yield client


@pytest.fixture
def mock_embed(monkeypatch):
    """Replace embed_texts in store.py with a deterministic fake."""
    async def _fake(texts: list[str]) -> list[list[float]]:
        return [FAKE_VECTOR for _ in texts]

    monkeypatch.setattr("app.knowledge.rag.store.embed_texts", _fake)
    return _fake


@pytest.fixture
def store(settings, mock_qdrant, mock_embed):
    """Return a SwipeStore wired to the mock Qdrant client."""
    from app.knowledge.rag.store import SwipeStore
    return SwipeStore(settings)


def _make_scored_point(payload: dict[str, Any], score: float = 0.92) -> MagicMock:
    point = MagicMock()
    point.payload = payload
    point.score = score
    return point


def _sample_swipe(**overrides) -> dict:
    base = {
        "text": "Your deploys take 47 minutes. Arcflow cuts that to 8.",
        "content_type": "landing_page",
        "framework": "pas",
        "industry": "devops",
        "source": "test",
        "notes": "test note",
    }
    return {**base, **overrides}


# ---------------------------------------------------------------------------
# embed_texts — unit tests with mocked OpenAI client
# ---------------------------------------------------------------------------


async def test_embed_texts_returns_empty_for_empty_input():
    from app.knowledge.rag.embeddings import embed_texts

    with patch("app.knowledge.rag.embeddings.AsyncOpenAI") as mock_cls:
        result = await embed_texts([])

    assert result == []
    mock_cls.return_value.embeddings.create.assert_not_called()


async def test_embed_texts_calls_openai_with_correct_model(monkeypatch, settings):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    from app.knowledge.rag.embeddings import embed_texts

    mock_item = MagicMock()
    mock_item.embedding = FAKE_VECTOR
    mock_item.index = 0

    mock_response = MagicMock()
    mock_response.data = [mock_item]

    with patch("app.knowledge.rag.embeddings.AsyncOpenAI") as mock_cls:
        mock_openai = AsyncMock()
        mock_openai.embeddings.create = AsyncMock(return_value=mock_response)
        mock_cls.return_value = mock_openai

        result = await embed_texts(["hello world"])

    mock_openai.embeddings.create.assert_called_once_with(
        model="text-embedding-3-small",
        input=["hello world"],
    )
    assert result == [FAKE_VECTOR]


async def test_embed_texts_batches_large_inputs(monkeypatch, settings):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    from app.knowledge.rag import embeddings as emb_module
    from app.knowledge.rag.embeddings import embed_texts

    # Force batch size of 3 so 7 texts → 3 batches
    original_batch = emb_module._BATCH_SIZE
    emb_module._BATCH_SIZE = 3

    def _make_response(texts):
        items = [MagicMock(embedding=FAKE_VECTOR, index=i) for i, _ in enumerate(texts)]
        resp = MagicMock()
        resp.data = items
        return resp

    with patch("app.knowledge.rag.embeddings.AsyncOpenAI") as mock_cls:
        mock_openai = AsyncMock()
        mock_openai.embeddings.create = AsyncMock(side_effect=lambda model, input: _make_response(input))
        mock_cls.return_value = mock_openai

        result = await embed_texts(["t"] * 7)

    assert mock_openai.embeddings.create.call_count == 3  # ceil(7/3)
    assert len(result) == 7

    emb_module._BATCH_SIZE = original_batch  # restore


# ---------------------------------------------------------------------------
# ensure_collection
# ---------------------------------------------------------------------------


async def test_ensure_collection_creates_when_missing(store, mock_qdrant):
    mock_qdrant.collection_exists.return_value = False
    await store.ensure_collection()
    mock_qdrant.create_collection.assert_called_once()
    call_kwargs = mock_qdrant.create_collection.call_args.kwargs
    assert call_kwargs["collection_name"] == "swipe_files"
    assert call_kwargs["vectors_config"].size == VECTOR_DIM


async def test_ensure_collection_skips_when_already_exists(store, mock_qdrant):
    mock_qdrant.collection_exists.return_value = True
    await store.ensure_collection()
    mock_qdrant.create_collection.assert_not_called()


async def test_ensure_collection_uses_cosine_distance(store, mock_qdrant):
    from qdrant_client.models import Distance

    mock_qdrant.collection_exists.return_value = False
    await store.ensure_collection()
    vp = mock_qdrant.create_collection.call_args.kwargs["vectors_config"]
    assert vp.distance == Distance.COSINE


# ---------------------------------------------------------------------------
# add_swipes
# ---------------------------------------------------------------------------


async def test_add_swipes_calls_upsert_once(store, mock_qdrant):
    await store.add_swipes([_sample_swipe()])
    mock_qdrant.upsert.assert_called_once()


async def test_add_swipes_targets_correct_collection(store, mock_qdrant):
    await store.add_swipes([_sample_swipe()])
    assert mock_qdrant.upsert.call_args.kwargs["collection_name"] == "swipe_files"


async def test_add_swipes_point_count_matches_input(store, mock_qdrant):
    swipes = [_sample_swipe(text=f"swipe {i}") for i in range(5)]
    await store.add_swipes(swipes)
    points = mock_qdrant.upsert.call_args.kwargs["points"]
    assert len(points) == 5


async def test_add_swipes_payload_fields_are_correct(store, mock_qdrant):
    swipe = _sample_swipe()
    await store.add_swipes([swipe])
    point = mock_qdrant.upsert.call_args.kwargs["points"][0]
    for field in ("text", "content_type", "framework", "industry", "source", "notes"):
        assert field in point.payload, f"Missing payload field: {field}"
    assert point.payload["text"] == swipe["text"]
    assert point.payload["content_type"] == "landing_page"


async def test_add_swipes_vector_has_correct_dimension(store, mock_qdrant):
    await store.add_swipes([_sample_swipe()])
    point = mock_qdrant.upsert.call_args.kwargs["points"][0]
    assert len(point.vector) == VECTOR_DIM


async def test_add_swipes_noop_for_empty_list(store, mock_qdrant):
    await store.add_swipes([])
    mock_qdrant.upsert.assert_not_called()


async def test_add_swipes_missing_optional_fields_default_empty(store, mock_qdrant):
    await store.add_swipes([{"text": "minimal swipe"}])
    point = mock_qdrant.upsert.call_args.kwargs["points"][0]
    assert point.payload["content_type"] == ""
    assert point.payload["framework"] == ""
    assert point.payload["industry"] == ""


# ---------------------------------------------------------------------------
# search — basic behaviour
# ---------------------------------------------------------------------------


async def test_search_calls_qdrant_search(store, mock_qdrant):
    mock_qdrant.search.return_value = []
    await store.search("great B2B copy")
    mock_qdrant.search.assert_called_once()


async def test_search_passes_correct_collection(store, mock_qdrant):
    mock_qdrant.search.return_value = []
    await store.search("query")
    assert mock_qdrant.search.call_args.kwargs["collection_name"] == "swipe_files"


async def test_search_passes_top_k_as_limit(store, mock_qdrant):
    mock_qdrant.search.return_value = []
    await store.search("query", top_k=6)
    assert mock_qdrant.search.call_args.kwargs["limit"] == 6


async def test_search_returns_formatted_dicts(store, mock_qdrant):
    payload = {
        "text": "Amazing copy",
        "content_type": "landing_page",
        "framework": "pas",
        "industry": "saas",
        "source": "test",
        "notes": "note",
    }
    mock_qdrant.search.return_value = [_make_scored_point(payload, score=0.88)]

    results = await store.search("landing page copy")

    assert len(results) == 1
    assert results[0]["text"] == "Amazing copy"
    assert results[0]["score"] == pytest.approx(0.88)
    assert results[0]["content_type"] == "landing_page"


async def test_search_result_includes_all_payload_fields(store, mock_qdrant):
    payload = {
        "text": "t",
        "content_type": "email",
        "framework": "aida",
        "industry": "fintech",
        "source": "src",
        "notes": "n",
    }
    mock_qdrant.search.return_value = [_make_scored_point(payload)]
    results = await store.search("query")
    for field in ("text", "content_type", "framework", "industry", "source", "notes", "score"):
        assert field in results[0], f"Missing field {field!r} in search result"


# ---------------------------------------------------------------------------
# search — content_type filtering
# ---------------------------------------------------------------------------


async def test_search_without_content_type_passes_none_filter(store, mock_qdrant):
    mock_qdrant.search.return_value = []
    await store.search("query")
    assert mock_qdrant.search.call_args.kwargs["query_filter"] is None


async def test_search_with_content_type_sets_filter(store, mock_qdrant):
    mock_qdrant.search.return_value = []
    await store.search("query", content_type="landing_page")
    query_filter = mock_qdrant.search.call_args.kwargs["query_filter"]
    assert query_filter is not None


async def test_search_content_type_filter_targets_correct_field(store, mock_qdrant):
    mock_qdrant.search.return_value = []
    await store.search("query", content_type="email")
    query_filter = mock_qdrant.search.call_args.kwargs["query_filter"]
    # Filter must have a must-clause for 'content_type'
    conditions = query_filter.must
    assert len(conditions) == 1
    assert conditions[0].key == "content_type"
    assert conditions[0].match.value == "email"


async def test_search_different_content_types_produce_different_filters(store, mock_qdrant):
    mock_qdrant.search.return_value = []

    await store.search("q", content_type="ad_copy")
    filter_ad = mock_qdrant.search.call_args.kwargs["query_filter"]

    await store.search("q", content_type="proposal")
    filter_proposal = mock_qdrant.search.call_args.kwargs["query_filter"]

    assert filter_ad.must[0].match.value == "ad_copy"
    assert filter_proposal.must[0].match.value == "proposal"
