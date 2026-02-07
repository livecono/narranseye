"""Stage 3: Synthesis - consolidate, deduplicate, filter findings."""

import json

from app.models.finding import Finding
from app.models.review_context import ReviewContext
from app.pipeline.stages.base import BaseStage
from app.utils.logging import get_logger

logger = get_logger("pipeline.synthesis")


class SynthesisStage(BaseStage):
    """Consolidate all agent findings: deduplicate, filter FA, generate summary."""

    async def execute(self, context: ReviewContext) -> ReviewContext:
        if not any(context.agent_findings.values()):
            logger.info("No agent findings to synthesize")
            context.final_findings = []
            context.pr_summary = "No issues found in this PR."
            return context

        # Prepare findings JSON for the synthesis prompt
        findings_json = {}
        for agent_name, findings in context.agent_findings.items():
            findings_json[agent_name] = json.dumps([f.model_dump() for f in findings], indent=2)

        if not self.config.agent:
            logger.warning("Synthesis stage has no agent, passing through all findings")
            context.final_findings = self._passthrough_filter(context)
            return context

        agent_config = self.config.agent
        template_vars = {
            "pr_info": context.pr_info,
            "agent_findings": context.agent_findings,
            "findings_json": findings_json,
        }

        system_prompt, user_prompt = self.template_engine.render(
            agent_config.prompt_template, template_vars
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            response = await self.llm_pool.chat(
                endpoint_id=agent_config.model,
                messages=messages,
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            result = json.loads(response)

            final_findings: list[Finding] = []
            for raw in result.get("final_findings", []):
                try:
                    final_findings.append(Finding(**raw))
                except Exception:
                    logger.debug("Skipping malformed synthesized finding")

            context.final_findings = final_findings
            context.pr_summary = result.get("pr_summary", "")

            logger.info(
                "Synthesis complete: %d findings (from %d total)",
                len(context.final_findings),
                sum(len(f) for f in context.agent_findings.values()),
            )
        except Exception:
            logger.exception("Synthesis LLM call failed, using passthrough filter")
            context.final_findings = self._passthrough_filter(context)
            context.pr_summary = "Synthesis failed - showing unfiltered findings."

        return context

    def _passthrough_filter(self, context: ReviewContext) -> list[Finding]:
        """Fallback: deduplicate by (file, line, title), filter low confidence."""
        all_findings: list[Finding] = []
        for findings in context.agent_findings.values():
            all_findings.extend(findings)

        # Deduplicate
        seen: set[tuple] = set()
        unique: list[Finding] = []
        for f in all_findings:
            key = (f.file_path, f.line_number, f.title.lower())
            if key not in seen:
                seen.add(key)
                unique.append(f)

        # Filter low confidence
        return [f for f in unique if f.confidence >= 0.5]
