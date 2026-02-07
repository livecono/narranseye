"""Stage 2: Parallel specialized review - run multiple agents concurrently."""

import asyncio

from app.agents.base import BaseAgent
from app.agents.builtin.bug_detector import BugDetectorAgent
from app.agents.builtin.concurrency import ConcurrencyAgent
from app.agents.builtin.memory_safety import MemorySafetyAgent
from app.agents.builtin.ssd_domain import SSDDomainAgent
from app.models.review_context import ReviewContext
from app.pipeline.stages.base import BaseStage
from app.utils.logging import get_logger

logger = get_logger("pipeline.parallel_review")

# Registry of built-in agent classes
AGENT_REGISTRY: dict[str, type[BaseAgent]] = {
    "bug_detector": BugDetectorAgent,
    "memory_safety": MemorySafetyAgent,
    "concurrency": ConcurrencyAgent,
    "ssd_domain": SSDDomainAgent,
}


class ParallelReviewStage(BaseStage):
    """Run multiple specialized agents in parallel."""

    async def execute(self, context: ReviewContext) -> ReviewContext:
        agents = self._create_agents(context)
        if not agents:
            logger.info("No agents to run in parallel review stage")
            return context

        logger.info("Running %d agents in parallel: %s", len(agents), [a.name for a in agents])

        tasks = [self._run_agent(agent, context) for agent in agents]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for agent, result in zip(agents, results, strict=True):
            if isinstance(result, Exception):
                logger.error("Agent %s failed: %s", agent.name, result)
                context.agent_findings[agent.name] = []
            else:
                context.agent_findings[agent.name] = result

        total = sum(len(f) for f in context.agent_findings.values())
        logger.info(
            "Parallel review complete: %d total findings from %d agents",
            total,
            len(agents),
        )
        return context

    def _create_agents(self, context: ReviewContext) -> list[BaseAgent]:
        agents: list[BaseAgent] = []
        enabled_agents = set(context.review_strategy.enabled_agents)

        for agent_config in self.config.agents:
            if not agent_config.enabled:
                continue
            if enabled_agents and agent_config.name not in enabled_agents:
                continue

            agent_cls = AGENT_REGISTRY.get(agent_config.name)
            if agent_cls is None:
                logger.warning("Unknown agent: %s", agent_config.name)
                continue

            agent = agent_cls(
                config=agent_config,
                llm_pool=self.llm_pool,
                template_engine=self.template_engine,
            )
            agents.append(agent)
        return agents

    def _apply_file_filter(self, context: ReviewContext) -> ReviewContext:
        """Filter files based on stage config."""
        if self.config.file_filter == "high_risk_only":
            high_risk_files = {
                path for path, level in context.file_risk_levels.items() if level == "high"
            }
            context.file_changes = [
                f for f in context.file_changes if f.file_path in high_risk_files
            ]
        return context

    async def _run_agent(self, agent: BaseAgent, context: ReviewContext):
        """Run a single agent and return its findings."""
        filtered_context = context.model_copy(deep=True)
        self._apply_file_filter(filtered_context)
        return await agent.review(filtered_context)
