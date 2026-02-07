"""Config loader: YAML base + DB overrides with deep merge."""

import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.config_manager.db_source import DBConfigSource
from app.utils.logging import get_logger

logger = get_logger("config_manager.loader")


class ConfigLoader:
    """Loads configuration from YAML and merges with DB overrides."""

    def __init__(self, session: AsyncSession):
        self._db_source = DBConfigSource(session)

    async def load_pipeline_config(self) -> dict:
        """Load pipeline config: YAML base + DB override."""
        base = self._load_yaml(str(settings.pipeline_config_path))
        overrides = await self._db_source.get_overrides("pipeline")

        if "pipeline" in overrides:
            merged = self._deep_merge(base, {"pipeline": overrides["pipeline"]})
        else:
            merged = base

        return merged

    async def load_llm_endpoints_config(self) -> dict:
        """Load LLM endpoints: YAML base + DB overrides (per-endpoint)."""
        base = self._load_yaml(str(settings.llm_endpoints_path))
        overrides = await self._db_source.get_overrides("llm_endpoints")

        # Merge individual endpoint overrides
        if overrides:
            base_endpoints = {ep["id"]: ep for ep in base.get("endpoints", [])}
            for key, value in overrides.items():
                if key.startswith("endpoint:"):
                    ep_id = key.split(":", 1)[1]
                    base_endpoints[ep_id] = value
            base["endpoints"] = list(base_endpoints.values())

        return base

    async def load_prompt_overrides(self) -> dict[str, str]:
        """Load prompt template overrides from DB."""
        overrides = await self._db_source.get_overrides("prompt")
        # For prompts, the value is the raw template text (stored as JSON string)
        result = {}
        for key, value in overrides.items():
            if isinstance(value, str):
                result[key] = value
            elif isinstance(value, dict) and "content" in value:
                result[key] = value["content"]
        return result

    @staticmethod
    def _load_yaml(path: str) -> dict:
        try:
            with open(path) as f:
                return yaml.safe_load(f) or {}
        except FileNotFoundError:
            logger.warning("YAML config not found: %s", path)
            return {}

    @staticmethod
    def _deep_merge(base: dict, override: dict) -> dict:
        """Recursively merge override into base."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = ConfigLoader._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
