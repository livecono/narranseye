"""Tests for base agent."""

import json
from unittest.mock import AsyncMock

import pytest

from app.agents.builtin.bug_detector import BugDetectorAgent
from app.models.pipeline_config import AgentConfig
from app.models.review_context import FileChange, PRInfo, ReviewContext, ReviewStrategy
from app.prompts.template_engine import TemplateEngine


@pytest.fixture
def agent_config():
    return AgentConfig(
        name="bug_detector",
        model="powerful-model-id",
        prompt_template="bug_detection.j2",
        max_files_per_call=5,
    )


@pytest.fixture
def review_context():
    return ReviewContext(
        review_id="test-123",
        pr_info=PRInfo(
            project_key="PROJ",
            repo_slug="repo",
            pr_id=1,
            title="Test PR",
        ),
        file_changes=[
            FileChange(
                file_path="src/test.cpp",
                language="cpp",
                diff_text="+int x = NULL;",
                changed_lines=[10],
            )
        ],
        file_contents={"src/test.cpp": "void foo() { int x = NULL; }"},
        review_strategy=ReviewStrategy(enabled_agents=["bug_detector"]),
    )


class TestBaseAgent:
    @pytest.mark.asyncio
    async def test_agent_returns_findings(self, agent_config, review_context, mock_llm_pool):
        llm_response = json.dumps(
            {
                "findings": [
                    {
                        "file_path": "src/test.cpp",
                        "line_number": 10,
                        "severity": "warning",
                        "category": "bug",
                        "title": "Null pointer assignment",
                        "description": "Assigning NULL to int",
                        "suggestion": "int x = 0;",
                        "confidence": 0.9,
                    }
                ]
            }
        )
        mock_llm_pool.chat = AsyncMock(return_value=llm_response)

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        agent = BugDetectorAgent(agent_config, mock_llm_pool, template_engine)

        findings = await agent.review(review_context)
        assert len(findings) == 1
        assert findings[0].title == "Null pointer assignment"
        assert findings[0].source_agent == "bug_detector"

    @pytest.mark.asyncio
    async def test_agent_handles_empty_response(self, agent_config, review_context, mock_llm_pool):
        mock_llm_pool.chat = AsyncMock(return_value='{"findings": []}')

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        agent = BugDetectorAgent(agent_config, mock_llm_pool, template_engine)

        findings = await agent.review(review_context)
        assert findings == []

    @pytest.mark.asyncio
    async def test_agent_handles_malformed_response(
        self, agent_config, review_context, mock_llm_pool
    ):
        mock_llm_pool.chat = AsyncMock(return_value="not valid json")

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        agent = BugDetectorAgent(agent_config, mock_llm_pool, template_engine)

        findings = await agent.review(review_context)
        assert findings == []

    @pytest.mark.asyncio
    async def test_agent_skips_deleted_files(self, agent_config, mock_llm_pool):
        context = ReviewContext(
            review_id="test-123",
            pr_info=PRInfo(project_key="PROJ", repo_slug="repo", pr_id=1, title="Test"),
            file_changes=[
                FileChange(file_path="src/old.cpp", is_deleted=True),
            ],
            review_strategy=ReviewStrategy(enabled_agents=["bug_detector"]),
        )

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        agent = BugDetectorAgent(agent_config, mock_llm_pool, template_engine)

        findings = await agent.review(context)
        assert findings == []
        mock_llm_pool.chat.assert_not_called()

    @pytest.mark.asyncio
    async def test_agent_respects_strategy(self, agent_config, review_context, mock_llm_pool):
        # Bug detector not in enabled agents
        review_context.review_strategy = ReviewStrategy(enabled_agents=["memory_safety"])

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        agent = BugDetectorAgent(agent_config, mock_llm_pool, template_engine)

        findings = await agent.review(review_context)
        assert findings == []
        mock_llm_pool.chat.assert_not_called()

    @pytest.mark.asyncio
    async def test_agent_handles_llm_exception(self, agent_config, review_context, mock_llm_pool):
        mock_llm_pool.chat = AsyncMock(side_effect=Exception("LLM timeout"))

        template_engine = TemplateEngine(prompts_dir="config/prompts")
        agent = BugDetectorAgent(agent_config, mock_llm_pool, template_engine)

        findings = await agent.review(review_context)
        assert findings == []
