"""Async LLM client wrapping the OpenAI SDK for on-premise compatible endpoints."""

from typing import Any

from openai import AsyncOpenAI

from app.llm.retry import CircuitBreaker, with_retry
from app.utils.logging import get_logger

logger = get_logger("llm.client")


class AsyncLLMClient:
    """Wraps a single OpenAI-compatible endpoint with retry and circuit breaker."""

    def __init__(
        self,
        endpoint_id: str,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 120.0,
    ):
        self.endpoint_id = endpoint_id
        self.model = model
        self._client = AsyncOpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
        )
        self._circuit_breaker = CircuitBreaker()

    @with_retry(max_retries=3, base_delay=2.0, retryable_exceptions=(Exception,))
    async def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 4096,
        response_format: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> str:
        """Send a chat completion request and return the assistant message content."""
        self._circuit_breaker.check()

        try:
            create_kwargs: dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                **kwargs,
            }
            if response_format:
                create_kwargs["response_format"] = response_format

            response = await self._client.chat.completions.create(**create_kwargs)
            content = response.choices[0].message.content or ""
            self._circuit_breaker.record_success()
            logger.debug("LLM response from %s: %d chars", self.endpoint_id, len(content))
            return content
        except Exception as exc:
            self._circuit_breaker.record_failure()
            logger.error("LLM call to %s failed: %s", self.endpoint_id, exc)
            raise

    async def close(self) -> None:
        await self._client.close()
