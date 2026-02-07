"""Base agent ABC with LLM call + structured output parsing."""

import json
from abc import ABC, abstractmethod

from app.llm.pool import LLMPool
from app.models.finding import Finding
from app.models.pipeline_config import AgentConfig
from app.models.review_context import FileChange, ReviewContext
from app.prompts.template_engine import TemplateEngine
from app.utils.logging import get_logger

logger = get_logger("agents.base")

_FINDING_OUTPUT_SCHEMA = """\
Respond in JSON format:
{
  "findings": [
    {
      "file_path": "<string>",
      "line_number": <int or null>,
      "severity": "critical" | "warning" | "suggestion" | "nitpick",
      "category": "bug" | "memory" | "concurrency" | "performance"
                 | "security" | "style" | "ssd_domain",
      "title": "<one-line summary>",
      "description": "<detailed explanation>",
      "suggestion": "<fix code or null>",
      "confidence": <float 0.0-1.0>
    }
  ]
}"""


class BaseAgent(ABC):
    """Abstract base for all review agents."""

    def __init__(
        self,
        config: AgentConfig,
        llm_pool: LLMPool,
        template_engine: TemplateEngine,
    ):
        self.config = config
        self.llm_pool = llm_pool
        self.template_engine = template_engine
        self.name = config.name

    @abstractmethod
    def get_template_name(self) -> str:
        """Return the Jinja2 template filename for this agent."""

    async def review(self, context: ReviewContext) -> list[Finding]:
        """Run this agent on the context and return findings."""
        files = self._select_files(context)
        if not files:
            logger.info("Agent %s: no files to review", self.name)
            return []

        all_findings: list[Finding] = []
        for batch in self._batch_files(files):
            for file_change in batch:
                findings = await self._review_file(context, file_change)
                all_findings.extend(findings)

        logger.info("Agent %s produced %d findings", self.name, len(all_findings))
        return all_findings

    def _select_files(self, context: ReviewContext) -> list[FileChange]:
        """Select files this agent should review based on strategy."""
        strategy = context.review_strategy
        if strategy.focus_areas and self.name in strategy.focus_areas:
            target_paths = set(strategy.focus_areas[self.name])
            return [f for f in context.file_changes if f.file_path in target_paths]
        if strategy.enabled_agents and self.name not in strategy.enabled_agents:
            return []
        return [f for f in context.file_changes if not f.is_deleted]

    def _batch_files(self, files: list[FileChange]) -> list[list[FileChange]]:
        batch_size = self.config.max_files_per_call
        return [files[i : i + batch_size] for i in range(0, len(files), batch_size)]

    async def _review_file(self, context: ReviewContext, file_change: FileChange) -> list[Finding]:
        """Review a single file by rendering prompt and calling LLM."""
        template_vars = self._build_template_vars(context, file_change)
        system_prompt, user_prompt = self.template_engine.render(
            self.get_template_name(), template_vars
        )
        user_prompt += f"\n\n{_FINDING_OUTPUT_SCHEMA}"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        try:
            response = await self.llm_pool.chat(
                endpoint_id=self.config.model,
                messages=messages,
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            return self._parse_findings(response, file_change.file_path)
        except Exception:
            logger.exception("Agent %s failed on %s", self.name, file_change.file_path)
            return []

    def _build_template_vars(self, context: ReviewContext, file_change: FileChange) -> dict:
        return {
            "pr_info": context.pr_info,
            "file_change": file_change,
            "file_content": context.file_contents.get(file_change.file_path, ""),
            "diff_text": file_change.diff_text,
            "domain_knowledge": "",
        }

    def _parse_findings(self, response: str, file_path: str) -> list[Finding]:
        try:
            data = json.loads(response)
            findings_raw = data.get("findings", [])
            findings: list[Finding] = []
            for item in findings_raw:
                item["source_agent"] = self.name
                item.setdefault("file_path", file_path)
                findings.append(Finding(**item))
            return findings
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.warning("Failed to parse findings from agent %s: %s", self.name, exc)
            return []
