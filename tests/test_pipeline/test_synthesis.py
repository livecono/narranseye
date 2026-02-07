"""Tests for synthesis stage."""

import json
from unittest.mock import AsyncMock

import pytest

from app.models.finding import Finding
from app.models.pipeline_config import AgentConfig, StageConfig
from app.models.review_context import PRInfo, ReviewContext
from app.pipeline.stages.synthesis import SynthesisStage
from app.prompts.template_engine import TemplateEngine


@pytest.fixture
def synthesis_config():
    return StageConfig(
        name="synthesis",
        type="single",
        agent=AgentConfig(
            name="synthesizer",
            model="powerful-model-id",
            prompt_template="synthesis.j2",
        ),
    )


@pytest.fixture
def context_with_findings():
    return ReviewContext(
        review_id="test-synth",
        pr_info=PRInfo(project_key="PROJ", repo_slug="repo", pr_id=1, title="Test"),
        agent_findings={
            "bug_detector": [
                Finding(
                    file_path="src/test.cpp",
                    line_number=10,
                    severity="warning",
                    category="bug",
                    title="Null pointer",
                    description="Potential null deref",
                    confidence=0.9,
                    source_agent="bug_detector",
                ),
            ],
            "memory_safety": [
                Finding(
                    file_path="src/test.cpp",
                    line_number=10,
                    severity="critical",
                    category="memory",
                    title="Null pointer dereference",
                    description="Confirmed null pointer dereference",
                    confidence=0.95,
                    source_agent="memory_safety",
                ),
            ],
        },
    )


class TestSynthesisStage:
    @pytest.mark.asyncio
    async def test_synthesis_with_llm(self, synthesis_config, context_with_findings, mock_llm_pool):
        synthesis_response = json.dumps(
            {
                "final_findings": [
                    {
                        "file_path": "src/test.cpp",
                        "line_number": 10,
                        "severity": "critical",
                        "category": "memory",
                        "title": "Null pointer dereference",
                        "description": "Confirmed null pointer dereference",
                        "confidence": 0.95,
                        "source_agent": "memory_safety",
                    }
                ],
                "pr_summary": "One critical memory issue found.",
            }
        )
        mock_llm_pool.chat = AsyncMock(return_value=synthesis_response)

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        stage = SynthesisStage(synthesis_config, mock_llm_pool, template_engine)

        result = await stage.execute(context_with_findings)
        assert len(result.final_findings) == 1
        assert result.final_findings[0].severity == "critical"
        assert "critical" in result.pr_summary.lower() or "memory" in result.pr_summary.lower()

    @pytest.mark.asyncio
    async def test_synthesis_passthrough_on_failure(
        self, synthesis_config, context_with_findings, mock_llm_pool
    ):
        mock_llm_pool.chat = AsyncMock(side_effect=Exception("LLM error"))

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        stage = SynthesisStage(synthesis_config, mock_llm_pool, template_engine)

        result = await stage.execute(context_with_findings)
        # Should fall back to passthrough filter
        assert len(result.final_findings) >= 1

    @pytest.mark.asyncio
    async def test_synthesis_empty_findings(self, synthesis_config, mock_llm_pool):
        context = ReviewContext(
            review_id="test-empty",
            pr_info=PRInfo(project_key="PROJ", repo_slug="repo", pr_id=1, title="Test"),
        )
        template_engine = TemplateEngine(prompts_dir="config/prompts")
        stage = SynthesisStage(synthesis_config, mock_llm_pool, template_engine)

        result = await stage.execute(context)
        assert result.final_findings == []
        assert "No issues" in result.pr_summary
