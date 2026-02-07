"""SSD domain agent: FTL, wear leveling, NAND operations, etc."""

from app.agents.base import BaseAgent
from app.models.review_context import FileChange, ReviewContext


class SSDDomainAgent(BaseAgent):
    def get_template_name(self) -> str:
        return self.config.prompt_template or "ssd_domain.j2"

    def _build_template_vars(self, context: ReviewContext, file_change: FileChange) -> dict:
        """Override to inject domain knowledge."""
        vars = super()._build_template_vars(context, file_change)
        # Domain knowledge will be injected by the prompt builder if available
        return vars
