"""Prompt builder: assembles role + domain knowledge + instructions."""

from pathlib import Path

import yaml

from app.config import settings
from app.utils.logging import get_logger

logger = get_logger("prompts.builder")


class PromptBuilder:
    """Loads domain knowledge and assembles template variables."""

    def __init__(self, config_dir: str | Path | None = None):
        self._config_dir = Path(config_dir or settings.config_dir)
        self._domain_knowledge: dict[str, str] = {}
        self._load_domain_knowledge()

    def _load_domain_knowledge(self) -> None:
        dk_path = self._config_dir / "domain_knowledge.yaml"
        if not dk_path.exists():
            logger.info("No domain_knowledge.yaml found, using empty knowledge base")
            return
        with open(dk_path) as f:
            raw = yaml.safe_load(f) or {}
        ssd = raw.get("ssd_firmware", {})
        self._domain_knowledge = {
            "conventions": ssd.get("conventions", ""),
            "common_pitfalls": ssd.get("common_pitfalls", ""),
        }
        logger.info("Loaded domain knowledge from %s", dk_path)

    def get_domain_knowledge(self) -> str:
        """Return formatted domain knowledge string for prompt injection."""
        parts = []
        if self._domain_knowledge.get("conventions"):
            parts.append(f"### Coding Conventions\n{self._domain_knowledge['conventions']}")
        if self._domain_knowledge.get("common_pitfalls"):
            parts.append(f"### Common Pitfalls\n{self._domain_knowledge['common_pitfalls']}")
        return "\n\n".join(parts)

    def reload(self) -> None:
        """Reload domain knowledge from disk."""
        self._domain_knowledge.clear()
        self._load_domain_knowledge()
