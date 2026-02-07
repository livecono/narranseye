"""Orchestrator: loads config, fetches PR data, runs the full pipeline."""

import uuid

import yaml

from app.clients.pr_api import PRApiClient
from app.config import settings
from app.core.diff_parser import DiffParser
from app.llm.pool import LLMPool
from app.models.pipeline_config import PipelineConfig
from app.models.review_context import ReviewContext
from app.pipeline.engine import PipelineEngine
from app.prompts.template_engine import TemplateEngine
from app.utils.logging import get_logger

logger = get_logger("agents.orchestrator")


class Orchestrator:
    """Top-level coordinator: config → fetch → parse → pipeline → submit."""

    def __init__(
        self,
        llm_pool: LLMPool,
        template_engine: TemplateEngine,
        pr_client: PRApiClient,
    ):
        self.llm_pool = llm_pool
        self.template_engine = template_engine
        self.pr_client = pr_client

    def _load_pipeline_config(self, overrides: dict | None = None) -> PipelineConfig:
        with open(settings.pipeline_config_path) as f:
            raw = yaml.safe_load(f)

        pipeline_data = raw.get("pipeline", {})
        if overrides:
            pipeline_data = self._deep_merge(pipeline_data, overrides)

        return PipelineConfig(**pipeline_data)

    async def run_review(
        self,
        project_key: str,
        repo_slug: str,
        pr_id: int,
        config_overrides: dict | None = None,
    ) -> ReviewContext:
        """Execute a full review pipeline for a PR."""
        review_id = str(uuid.uuid4())
        logger.info("Starting review %s for %s/%s PR#%d", review_id, project_key, repo_slug, pr_id)

        # 1. Load config
        pipeline_config = self._load_pipeline_config(config_overrides)

        # 2. Fetch PR data
        pr_info = await self.pr_client.get_pr_info(project_key, repo_slug, pr_id)
        diff_text = await self.pr_client.get_pr_diff(project_key, repo_slug, pr_id)

        # 3. Parse diff
        file_changes = DiffParser.parse(diff_text)

        # 4. Fetch file contents
        file_contents: dict[str, str] = {}
        for fc in file_changes:
            if not fc.is_deleted:
                content = await self.pr_client.get_file_content(
                    project_key, repo_slug, pr_id, fc.file_path
                )
                file_contents[fc.file_path] = content

        # 5. Build context
        context = ReviewContext(
            review_id=review_id,
            pr_info=pr_info,
            file_changes=file_changes,
            file_contents=file_contents,
        )

        # 6. Execute pipeline
        engine = PipelineEngine(pipeline_config, self.llm_pool, self.template_engine)
        context = await engine.execute(context)

        # 7. Submit results
        await self.pr_client.submit_review(project_key, repo_slug, pr_id, context)

        logger.info("Review %s completed: %d findings", review_id, len(context.final_findings))
        return context

    @staticmethod
    def _deep_merge(base: dict, override: dict) -> dict:
        """Deep merge override into base dict."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = Orchestrator._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
