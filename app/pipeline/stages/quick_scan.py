"""Stage 1: Quick scan - classify files by risk, decide review strategy."""

import json

from app.models.finding import Finding
from app.models.review_context import ReviewContext, ReviewStrategy
from app.pipeline.stages.base import BaseStage
from app.utils.logging import get_logger

logger = get_logger("pipeline.quick_scan")


class QuickScanStage(BaseStage):
    """Fast initial scan: classify files by risk and decide which agents to activate."""

    async def execute(self, context: ReviewContext) -> ReviewContext:
        if not self.config.agent:
            logger.warning("QuickScan stage has no agent configured, using defaults")
            context.file_risk_levels = {f.file_path: "high" for f in context.file_changes}
            context.review_strategy = ReviewStrategy(
                enabled_agents=["bug_detector", "memory_safety", "concurrency", "ssd_domain"]
            )
            return context

        agent_config = self.config.agent
        template_vars = {
            "pr_info": context.pr_info,
            "file_changes": context.file_changes,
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

            context.file_risk_levels = result.get("file_risk_levels", {})
            enabled = result.get("enabled_agents", [])
            context.review_strategy = ReviewStrategy(enabled_agents=enabled)

            # Parse preliminary findings
            for raw in result.get("preliminary_findings", []):
                raw["source_agent"] = "quick_scanner"
                try:
                    finding = Finding(**raw)
                    context.agent_findings.setdefault("quick_scanner", []).append(finding)
                except Exception:
                    logger.debug("Skipping malformed preliminary finding")

            logger.info(
                "QuickScan: %d files classified, agents=%s",
                len(context.file_risk_levels),
                enabled,
            )
        except Exception:
            logger.exception("QuickScan LLM call failed, falling back to all-high")
            context.file_risk_levels = {f.file_path: "high" for f in context.file_changes}
            context.review_strategy = ReviewStrategy(
                enabled_agents=["bug_detector", "memory_safety", "concurrency", "ssd_domain"]
            )

        return context
