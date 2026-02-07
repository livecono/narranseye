"""Tests for pipeline engine."""

import json
from unittest.mock import AsyncMock

import pytest

from app.models.pipeline_config import AgentConfig, PipelineConfig, StageConfig
from app.models.review_context import ReviewContext
from app.pipeline.engine import PipelineEngine
from app.prompts.template_engine import TemplateEngine


@pytest.fixture
def review_context(sample_pr_info):
    from app.models.review_context import FileChange

    return ReviewContext(
        review_id="test-review-123",
        pr_info=sample_pr_info,
        file_changes=[
            FileChange(
                file_path="src/ftl/mapping.cpp",
                language="cpp",
                diff_text="+ int x = 0;",
                changed_lines=[101, 102, 103],
            )
        ],
        file_contents={"src/ftl/mapping.cpp": "void foo() { int x = 0; }"},
    )


@pytest.fixture
def simple_pipeline_config():
    return PipelineConfig(
        stages=[
            StageConfig(
                name="quick_scan",
                type="single",
                agent=AgentConfig(
                    name="quick_scanner",
                    model="fast-model-id",
                    prompt_template="quick_scan.j2",
                ),
            ),
            StageConfig(
                name="synthesis",
                type="single",
                agent=AgentConfig(
                    name="synthesizer",
                    model="powerful-model-id",
                    prompt_template="synthesis.j2",
                ),
            ),
        ]
    )


class TestPipelineEngine:
    @pytest.mark.asyncio
    async def test_engine_executes_stages_sequentially(
        self, simple_pipeline_config, review_context, mock_llm_pool
    ):
        # Mock quick scan response with a preliminary finding so synthesis stage runs
        quick_scan_response = json.dumps(
            {
                "file_risk_levels": {"src/ftl/mapping.cpp": "high"},
                "enabled_agents": ["bug_detector"],
                "preliminary_findings": [
                    {
                        "file_path": "src/ftl/mapping.cpp",
                        "line_number": 101,
                        "severity": "warning",
                        "category": "bug",
                        "title": "Potential issue",
                        "description": "Quick scan found a potential issue",
                        "confidence": 0.7,
                    }
                ],
            }
        )
        synthesis_response = json.dumps(
            {
                "final_findings": [],
                "pr_summary": "No issues found.",
            }
        )
        mock_llm_pool.chat = AsyncMock(side_effect=[quick_scan_response, synthesis_response])

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        engine = PipelineEngine(simple_pipeline_config, mock_llm_pool, template_engine)

        result = await engine.execute(review_context)

        assert result.review_id == "test-review-123"
        assert mock_llm_pool.chat.call_count == 2

    @pytest.mark.asyncio
    async def test_engine_handles_empty_stages(self, review_context, mock_llm_pool):
        config = PipelineConfig(stages=[])
        template_engine = TemplateEngine(prompts_dir="config/prompts")
        engine = PipelineEngine(config, mock_llm_pool, template_engine)

        result = await engine.execute(review_context)
        assert result.review_id == "test-review-123"

    @pytest.mark.asyncio
    async def test_engine_skips_unknown_stages(self, review_context, mock_llm_pool):
        config = PipelineConfig(stages=[StageConfig(name="nonexistent_stage", type="single")])
        template_engine = TemplateEngine(prompts_dir="config/prompts")
        engine = PipelineEngine(config, mock_llm_pool, template_engine)

        result = await engine.execute(review_context)
        assert result.review_id == "test-review-123"
