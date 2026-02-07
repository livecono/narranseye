"""FastAPI application with lifespan management."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agents.orchestrator import Orchestrator
from app.api.router import api_router
from app.clients.pr_api import PRApiClient
from app.llm.pool import LLMPool
from app.prompts.builder import PromptBuilder
from app.prompts.template_engine import TemplateEngine
from app.utils.logging import get_logger, setup_logging

logger = get_logger("main")

# Global instances (initialized in lifespan)
_llm_pool: LLMPool | None = None
_template_engine: TemplateEngine | None = None
_prompt_builder: PromptBuilder | None = None
_pr_client: PRApiClient | None = None
_orchestrator: Orchestrator | None = None


def get_orchestrator() -> Orchestrator:
    if _orchestrator is None:
        raise RuntimeError("Application not initialized")
    return _orchestrator


def get_llm_pool() -> LLMPool:
    if _llm_pool is None:
        raise RuntimeError("Application not initialized")
    return _llm_pool


def get_template_engine() -> TemplateEngine:
    if _template_engine is None:
        raise RuntimeError("Application not initialized")
    return _template_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _llm_pool, _template_engine, _prompt_builder, _pr_client, _orchestrator

    setup_logging()
    logger.info("Starting Narranseye...")

    # Initialize components
    _llm_pool = LLMPool()
    try:
        _llm_pool.load_from_yaml()
    except FileNotFoundError:
        logger.warning("LLM endpoints config not found, starting with empty pool")

    _template_engine = TemplateEngine()
    _prompt_builder = PromptBuilder()
    _pr_client = PRApiClient()

    _orchestrator = Orchestrator(
        llm_pool=_llm_pool,
        template_engine=_template_engine,
        pr_client=_pr_client,
    )

    logger.info("Narranseye started")
    yield

    # Cleanup
    logger.info("Shutting down Narranseye...")
    if _llm_pool:
        await _llm_pool.close()
    if _pr_client:
        await _pr_client.close()
    logger.info("Narranseye stopped")


app = FastAPI(
    title="Narranseye",
    description="AI Code Review System for SSD Firmware",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(api_router)
