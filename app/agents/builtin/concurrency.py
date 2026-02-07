"""Concurrency agent: race conditions, deadlocks, etc."""

from app.agents.base import BaseAgent


class ConcurrencyAgent(BaseAgent):
    def get_template_name(self) -> str:
        return self.config.prompt_template or "concurrency.j2"
