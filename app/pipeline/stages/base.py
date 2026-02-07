"""Base stage ABC for pipeline stages."""

from abc import ABC, abstractmethod

from app.llm.pool import LLMPool
from app.models.pipeline_config import StageConfig
from app.models.review_context import ReviewContext
from app.prompts.template_engine import TemplateEngine


class BaseStage(ABC):
    """Abstract base for a pipeline stage."""

    def __init__(
        self,
        config: StageConfig,
        llm_pool: LLMPool,
        template_engine: TemplateEngine,
    ):
        self.config = config
        self.llm_pool = llm_pool
        self.template_engine = template_engine
        self.name = config.name

    @abstractmethod
    async def execute(self, context: ReviewContext) -> ReviewContext:
        """Execute this stage, mutating and returning the context."""
