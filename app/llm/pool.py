"""LLM pool: manages multiple endpoints with concurrency limits."""

import asyncio
import os

import yaml

from app.config import settings
from app.llm.client import AsyncLLMClient
from app.models.pipeline_config import LLMEndpointConfig, LLMEndpointsConfig
from app.utils.logging import get_logger

logger = get_logger("llm.pool")


class LLMPool:
    """Manages a pool of LLM clients, one per configured endpoint."""

    def __init__(self) -> None:
        self._clients: dict[str, AsyncLLMClient] = {}
        self._semaphores: dict[str, asyncio.Semaphore] = {}

    def load_from_yaml(self, path: str | None = None) -> None:
        yaml_path = path or str(settings.llm_endpoints_path)
        with open(yaml_path) as f:
            raw = yaml.safe_load(f)
        config = LLMEndpointsConfig(**raw)
        for ep in config.endpoints:
            self.register_endpoint(ep)
        logger.info("Loaded %d LLM endpoints from %s", len(config.endpoints), yaml_path)

    def register_endpoint(self, ep: LLMEndpointConfig) -> None:
        api_key = os.environ.get(ep.api_key_env, "")
        client = AsyncLLMClient(
            endpoint_id=ep.id,
            base_url=ep.base_url,
            api_key=api_key,
            model=ep.model,
            timeout=float(ep.timeout_seconds),
        )
        self._clients[ep.id] = client
        self._semaphores[ep.id] = asyncio.Semaphore(ep.max_concurrency)
        logger.info("Registered LLM endpoint: %s (%s)", ep.id, ep.name)

    def get_client(self, endpoint_id: str) -> AsyncLLMClient:
        if endpoint_id not in self._clients:
            raise KeyError(f"LLM endpoint '{endpoint_id}' not found in pool")
        return self._clients[endpoint_id]

    def get_semaphore(self, endpoint_id: str) -> asyncio.Semaphore:
        if endpoint_id not in self._semaphores:
            raise KeyError(f"LLM endpoint '{endpoint_id}' not found in pool")
        return self._semaphores[endpoint_id]

    async def chat(
        self,
        endpoint_id: str,
        messages: list[dict[str, str]],
        **kwargs,
    ) -> str:
        """Send a chat request with concurrency control."""
        client = self.get_client(endpoint_id)
        semaphore = self.get_semaphore(endpoint_id)
        async with semaphore:
            return await client.chat(messages, **kwargs)

    async def close(self) -> None:
        for client in self._clients.values():
            await client.close()
        self._clients.clear()
        self._semaphores.clear()
