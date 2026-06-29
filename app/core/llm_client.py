from __future__ import annotations

import time
import uuid
from typing import Any, TypeVar

from openai import APITimeoutError, AsyncOpenAI, RateLimitError
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import Settings
from app.core.cost import estimate_cost
from app.logging_conf import get_logger, log_llm_call

T = TypeVar("T", bound=BaseModel)

_TASK_TO_MODEL_ATTR: dict[str, str] = {
    "creative": "default_model",
    "parse": "cheap_model",
    "critique": "cheap_model",
}


class LLMResponse(BaseModel):
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    latency_ms: float


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
        self._logger = get_logger(__name__)
        self._total_cost_usd: float = 0.0

    @property
    def total_cost_usd(self) -> float:
        """Cumulative cost (USD) across all completions on this client instance."""
        return self._total_cost_usd

    def route(self, task: str) -> str:
        attr = _TASK_TO_MODEL_ATTR.get(task, "default_model")
        return getattr(self._settings, attr)

    async def _call_api(
        self,
        *,
        messages: list[dict],
        model: str,
        temperature: float,
        max_tokens: int,
        agent: str,
        request_id: str,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            kwargs["response_format"] = response_format

        t0 = time.perf_counter()
        raw = await self._client.chat.completions.create(**kwargs)
        latency_ms = (time.perf_counter() - t0) * 1000

        prompt_tokens: int = raw.usage.prompt_tokens
        completion_tokens: int = raw.usage.completion_tokens

        try:
            cost_usd = estimate_cost(model, prompt_tokens, completion_tokens)
        except ValueError:
            cost_usd = 0.0

        self._total_cost_usd += cost_usd

        log_llm_call(
            self._logger,
            agent=agent,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
            request_id=request_id,
        )

        return LLMResponse(
            text=raw.choices[0].message.content or "",
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
        )

    async def _complete_with_retry(
        self,
        *,
        messages: list[dict],
        model: str,
        temperature: float,
        max_tokens: int,
        agent: str,
        request_id: str,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        # Inner function so the closure captures all resolved params; @retry
        # creates a new retrying wrapper each call which is fine for our volume.
        @retry(
            retry=retry_if_exception_type((RateLimitError, APITimeoutError)),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            stop=stop_after_attempt(3),
            reraise=True,
        )
        async def _attempt() -> LLMResponse:
            return await self._call_api(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                agent=agent,
                request_id=request_id,
                response_format=response_format,
            )

        return await _attempt()

    async def complete(
        self,
        *,
        messages: list[dict],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        agent: str = "unknown",
        request_id: str | None = None,
    ) -> LLMResponse:
        return await self._complete_with_retry(
            messages=messages,
            model=model or self._settings.default_model,
            temperature=temperature,
            max_tokens=max_tokens,
            agent=agent,
            request_id=request_id or str(uuid.uuid4()),
        )

    async def complete_json(
        self,
        *,
        messages: list[dict],
        schema: type[T],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        agent: str = "unknown",
        request_id: str | None = None,
    ) -> T:
        resolved_model = model or self._settings.default_model
        resolved_request_id = request_id or str(uuid.uuid4())
        json_format: dict[str, Any] = {"type": "json_object"}

        response = await self._complete_with_retry(
            messages=messages,
            model=resolved_model,
            temperature=temperature,
            max_tokens=max_tokens,
            agent=agent,
            request_id=resolved_request_id,
            response_format=json_format,
        )

        try:
            return schema.model_validate_json(response.text)
        except ValidationError:
            correction_messages = [
                *messages,
                {"role": "assistant", "content": response.text},
                {
                    "role": "user",
                    "content": (
                        "Your previous output was invalid JSON. "
                        "Return ONLY valid JSON matching the schema."
                    ),
                },
            ]
            corrected = await self._complete_with_retry(
                messages=correction_messages,
                model=resolved_model,
                temperature=temperature,
                max_tokens=max_tokens,
                agent=agent,
                request_id=resolved_request_id,
                response_format=json_format,
            )
            return schema.model_validate_json(corrected.text)
