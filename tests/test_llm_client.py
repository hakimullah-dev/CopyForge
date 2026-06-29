import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from openai import RateLimitError
from pydantic import BaseModel
from structlog.testing import capture_logs

from app.core.llm_client import LLMClient, LLMResponse

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_response(
    content: str,
    prompt_tokens: int = 100,
    completion_tokens: int = 50,
) -> MagicMock:
    r = MagicMock()
    r.choices[0].message.content = content
    r.usage.prompt_tokens = prompt_tokens
    r.usage.completion_tokens = completion_tokens
    return r


def _rate_limit_error() -> RateLimitError:
    return RateLimitError(
        "rate limited",
        response=httpx.Response(
            429,
            request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"),
        ),
        body=None,
    )


class _Schema(BaseModel):
    name: str
    value: int


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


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
def client(settings):
    c = LLMClient(settings)
    # Replace the real AsyncOpenAI client with a controllable mock.
    c._client = MagicMock()
    c._client.chat.completions.create = AsyncMock()
    return c


# ---------------------------------------------------------------------------
# complete() — happy path
# ---------------------------------------------------------------------------


async def test_complete_returns_llm_response(client):
    client._client.chat.completions.create.return_value = _mock_response("Hello!", 100, 50)

    resp = await client.complete(messages=[{"role": "user", "content": "hi"}])

    assert isinstance(resp, LLMResponse)
    assert resp.text == "Hello!"
    assert resp.prompt_tokens == 100
    assert resp.completion_tokens == 50
    assert resp.latency_ms >= 0


async def test_complete_defaults_to_gpt4o(client):
    client._client.chat.completions.create.return_value = _mock_response("ok")

    await client.complete(messages=[{"role": "user", "content": "hi"}])

    model = client._client.chat.completions.create.call_args.kwargs["model"]
    assert model == "gpt-4o"


async def test_complete_model_override(client):
    client._client.chat.completions.create.return_value = _mock_response("ok")

    await client.complete(
        messages=[{"role": "user", "content": "hi"}],
        model="gpt-4o-mini",
    )

    model = client._client.chat.completions.create.call_args.kwargs["model"]
    assert model == "gpt-4o-mini"


# ---------------------------------------------------------------------------
# complete() — cost + log telemetry
# ---------------------------------------------------------------------------


async def test_complete_computes_cost(client):
    # 1 000 input @ $2.50/M + 500 output @ $10.00/M = 0.0075
    client._client.chat.completions.create.return_value = _mock_response("ok", 1_000, 500)

    resp = await client.complete(
        messages=[{"role": "user", "content": "hi"}],
        model="gpt-4o",
    )

    assert resp.cost_usd == pytest.approx(0.0075)


async def test_complete_emits_llm_call_log(client):
    client._client.chat.completions.create.return_value = _mock_response("hello")

    with capture_logs() as logs:
        await client.complete(messages=[{"role": "user", "content": "hi"}])

    assert len(logs) == 1
    log = logs[0]
    assert log["event"] == "llm_call"
    assert "cost_usd" in log
    assert "latency_ms" in log
    assert "prompt_tokens" in log
    assert "completion_tokens" in log
    assert "agent" in log
    assert "model" in log
    assert "request_id" in log


# ---------------------------------------------------------------------------
# complete() — retry behaviour
# ---------------------------------------------------------------------------


async def test_retry_then_succeed(client, monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    client._client.chat.completions.create.side_effect = [
        _rate_limit_error(),
        _mock_response("success after retry"),
    ]

    resp = await client.complete(messages=[{"role": "user", "content": "hi"}])

    assert resp.text == "success after retry"
    assert client._client.chat.completions.create.call_count == 2


async def test_retry_exhausted_reraises(client, monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    client._client.chat.completions.create.side_effect = _rate_limit_error()

    with pytest.raises(RateLimitError):
        await client.complete(messages=[{"role": "user", "content": "hi"}])

    assert client._client.chat.completions.create.call_count == 3


# ---------------------------------------------------------------------------
# complete_json() — parsing
# ---------------------------------------------------------------------------


async def test_complete_json_returns_pydantic_model(client):
    client._client.chat.completions.create.return_value = _mock_response(
        '{"name": "widget", "value": 42}'
    )

    result = await client.complete_json(
        messages=[{"role": "user", "content": "give json"}],
        schema=_Schema,
    )

    assert isinstance(result, _Schema)
    assert result.name == "widget"
    assert result.value == 42


async def test_complete_json_uses_json_mode(client):
    client._client.chat.completions.create.return_value = _mock_response(
        '{"name": "x", "value": 1}'
    )

    await client.complete_json(
        messages=[{"role": "user", "content": "json please"}],
        schema=_Schema,
    )

    rf = client._client.chat.completions.create.call_args.kwargs.get("response_format")
    assert rf == {"type": "json_object"}


async def test_complete_json_parse_failure_sends_correction(client):
    client._client.chat.completions.create.side_effect = [
        _mock_response("this is not json!!!"),
        _mock_response('{"name": "fixed", "value": 7}'),
    ]

    result = await client.complete_json(
        messages=[{"role": "user", "content": "give json"}],
        schema=_Schema,
    )

    assert result.name == "fixed"
    assert result.value == 7
    assert client._client.chat.completions.create.call_count == 2

    # Correction turn must include the "invalid JSON" prompt
    second_call_messages = client._client.chat.completions.create.call_args_list[1].kwargs[
        "messages"
    ]
    correction_texts = [m.get("content", "") for m in second_call_messages]
    assert any("invalid JSON" in t for t in correction_texts)


async def test_complete_json_emits_log_for_each_call(client):
    client._client.chat.completions.create.side_effect = [
        _mock_response("bad json!!!"),
        _mock_response('{"name": "ok", "value": 0}'),
    ]

    with capture_logs() as logs:
        await client.complete_json(
            messages=[{"role": "user", "content": "json"}],
            schema=_Schema,
        )

    # One log per API call (initial + correction)
    assert len(logs) == 2
    assert all(log["event"] == "llm_call" for log in logs)


# ---------------------------------------------------------------------------
# route()
# ---------------------------------------------------------------------------


def test_route_creative_returns_default_model(client):
    assert client.route("creative") == "gpt-4o"


def test_route_parse_returns_cheap_model(client):
    assert client.route("parse") == "gpt-4o-mini"


def test_route_critique_returns_cheap_model(client):
    assert client.route("critique") == "gpt-4o-mini"


def test_route_unknown_task_returns_default_model(client):
    assert client.route("summarise") == "gpt-4o"
