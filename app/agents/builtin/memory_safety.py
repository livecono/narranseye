"""Memory safety agent: memory leaks, use-after-free, double-free, etc."""

from app.agents.base import BaseAgent


class MemorySafetyAgent(BaseAgent):
    def get_template_name(self) -> str:
        return self.config.prompt_template or "memory_safety.j2"
