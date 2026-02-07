"""DB source for runtime config overrides."""

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.config_override import ConfigOverride
from app.utils.logging import get_logger

logger = get_logger("config_manager.db_source")


class DBConfigSource:
    """Reads/writes config overrides from the database."""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_overrides(self, config_type: str) -> dict[str, dict]:
        """Get all active overrides for a given config type."""
        stmt = select(ConfigOverride).where(
            ConfigOverride.config_type == config_type,
            ConfigOverride.is_active.is_(True),
        )
        result = await self._session.execute(stmt)
        overrides = {}
        for row in result.scalars().all():
            try:
                overrides[row.config_key] = json.loads(row.config_value)
            except json.JSONDecodeError:
                logger.warning(
                    "Invalid JSON in config override: %s/%s",
                    config_type,
                    row.config_key,
                )
        return overrides

    async def set_override(self, config_type: str, config_key: str, config_value: dict) -> None:
        """Set or update an override."""
        stmt = select(ConfigOverride).where(
            ConfigOverride.config_type == config_type,
            ConfigOverride.config_key == config_key,
        )
        result = await self._session.execute(stmt)
        override = result.scalar_one_or_none()

        if override:
            override.config_value = json.dumps(config_value)
            override.is_active = True
        else:
            override = ConfigOverride(
                config_type=config_type,
                config_key=config_key,
                config_value=json.dumps(config_value),
                is_active=True,
            )
            self._session.add(override)
        await self._session.commit()

    async def delete_override(self, config_type: str, config_key: str) -> bool:
        """Delete an override. Returns True if found and deleted."""
        stmt = select(ConfigOverride).where(
            ConfigOverride.config_type == config_type,
            ConfigOverride.config_key == config_key,
        )
        result = await self._session.execute(stmt)
        override = result.scalar_one_or_none()
        if override:
            await self._session.delete(override)
            await self._session.commit()
            return True
        return False
