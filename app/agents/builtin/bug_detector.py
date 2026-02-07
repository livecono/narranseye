"""Bug detection agent: logic errors, null pointers, buffer overflows, etc."""

from app.agents.base import BaseAgent


class BugDetectorAgent(BaseAgent):
    def get_template_name(self) -> str:
        return self.config.prompt_template or "bug_detection.j2"
