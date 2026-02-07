"""Pipeline engine: executes stages sequentially."""

from app.llm.pool import LLMPool
from app.models.pipeline_config import PipelineConfig
from app.models.review_context import ReviewContext
from app.pipeline.stages.base import BaseStage
from app.pipeline.stages.parallel_review import ParallelReviewStage
from app.pipeline.stages.quick_scan import QuickScanStage
from app.pipeline.stages.synthesis import SynthesisStage
from app.prompts.template_engine import TemplateEngine
from app.utils.logging import get_logger

logger = get_logger("pipeline.engine")

STAGE_REGISTRY: dict[str, type[BaseStage]] = {
    "quick_scan": QuickScanStage,
    "deep_review": ParallelReviewStage,
    "synthesis": SynthesisStage,
}


class PipelineEngine:
    """Executes a sequence of pipeline stages on a ReviewContext."""

    def __init__(
        self,
        config: PipelineConfig,
        llm_pool: LLMPool,
        template_engine: TemplateEngine,
    ):
        self.config = config
        self.llm_pool = llm_pool
        self.template_engine = template_engine
        self._stages: list[BaseStage] = self._build_stages()

    def _build_stages(self) -> list[BaseStage]:
        stages: list[BaseStage] = []
        for stage_config in self.config.stages:
            stage_cls = STAGE_REGISTRY.get(stage_config.name)
            if stage_cls is None:
                logger.warning("Unknown stage: %s, skipping", stage_config.name)
                continue
            stage = stage_cls(
                config=stage_config,
                llm_pool=self.llm_pool,
                template_engine=self.template_engine,
            )
            stages.append(stage)
        return stages

    async def execute(self, context: ReviewContext) -> ReviewContext:
        """Run all stages sequentially, returning the final context."""
        logger.info(
            "Starting pipeline for review %s (%d stages)",
            context.review_id,
            len(self._stages),
        )
        for stage in self._stages:
            logger.info("Executing stage: %s", stage.name)
            context = await stage.execute(context)
            logger.info("Stage %s complete", stage.name)

        logger.info("Pipeline complete: %d final findings", len(context.final_findings))
        return context
