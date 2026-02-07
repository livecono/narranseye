"""Config management API endpoints."""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.config import (
    LLMEndpointCreateRequest,
    LLMEndpointResponse,
    PipelineConfigResponse,
    PipelineConfigUpdateRequest,
    PromptTemplateResponse,
    PromptTemplateUpdateRequest,
)
from app.db.models.config_override import ConfigOverride
from app.db.session import get_session
from app.utils.logging import get_logger

router = APIRouter(prefix="/api/v1/config", tags=["config"])
logger = get_logger("api.config")


# --- Pipeline Config ---


@router.get("/pipeline", response_model=PipelineConfigResponse)
async def get_pipeline_config(
    session: AsyncSession = Depends(get_session),
):
    """Get current effective pipeline configuration."""
    from app.config_manager.loader import ConfigLoader

    loader = ConfigLoader(session)
    config = await loader.load_pipeline_config()
    return PipelineConfigResponse(config=config)


@router.put("/pipeline", response_model=PipelineConfigResponse)
async def update_pipeline_config(
    request: PipelineConfigUpdateRequest,
    session: AsyncSession = Depends(get_session),
):
    """Save pipeline configuration override."""
    stmt = select(ConfigOverride).where(
        ConfigOverride.config_type == "pipeline",
        ConfigOverride.config_key == "pipeline",
    )
    result = await session.execute(stmt)
    override = result.scalar_one_or_none()

    if override:
        override.config_value = json.dumps(request.config)
        override.is_active = True
    else:
        override = ConfigOverride(
            config_type="pipeline",
            config_key="pipeline",
            config_value=json.dumps(request.config),
            is_active=True,
        )
        session.add(override)

    await session.commit()
    logger.info("Pipeline config override saved")

    from app.config_manager.loader import ConfigLoader

    loader = ConfigLoader(session)
    config = await loader.load_pipeline_config()
    return PipelineConfigResponse(config=config)


# --- LLM Endpoints ---


@router.get("/llm-endpoints", response_model=list[LLMEndpointResponse])
async def list_llm_endpoints(
    session: AsyncSession = Depends(get_session),
):
    """List LLM endpoint configurations."""
    from app.config_manager.loader import ConfigLoader

    loader = ConfigLoader(session)
    endpoints_config = await loader.load_llm_endpoints_config()
    endpoints = endpoints_config.get("endpoints", [])
    return [
        LLMEndpointResponse(
            id=ep["id"],
            name=ep["name"],
            base_url=ep["base_url"],
            model=ep["model"],
            max_concurrency=ep.get("max_concurrency", 5),
            timeout_seconds=ep.get("timeout_seconds", 120),
        )
        for ep in endpoints
    ]


@router.post("/llm-endpoints", response_model=LLMEndpointResponse, status_code=201)
async def create_llm_endpoint(
    request: LLMEndpointCreateRequest,
    session: AsyncSession = Depends(get_session),
):
    """Add a new LLM endpoint override."""
    override = ConfigOverride(
        config_type="llm_endpoints",
        config_key=f"endpoint:{request.id}",
        config_value=json.dumps(request.model_dump()),
        is_active=True,
    )
    session.add(override)
    await session.commit()
    logger.info("LLM endpoint override created: %s", request.id)

    return LLMEndpointResponse(
        id=request.id,
        name=request.name,
        base_url=request.base_url,
        model=request.model,
        max_concurrency=request.max_concurrency,
        timeout_seconds=request.timeout_seconds,
    )


@router.delete("/llm-endpoints/{endpoint_id}", status_code=204)
async def delete_llm_endpoint(
    endpoint_id: str,
    session: AsyncSession = Depends(get_session),
):
    """Delete an LLM endpoint override."""
    stmt = select(ConfigOverride).where(
        ConfigOverride.config_type == "llm_endpoints",
        ConfigOverride.config_key == f"endpoint:{endpoint_id}",
    )
    result = await session.execute(stmt)
    override = result.scalar_one_or_none()
    if not override:
        raise HTTPException(status_code=404, detail="Endpoint override not found")

    await session.delete(override)
    await session.commit()
    logger.info("LLM endpoint override deleted: %s", endpoint_id)


# --- Prompt Templates ---


@router.get("/prompts", response_model=list[PromptTemplateResponse])
async def list_prompts(
    session: AsyncSession = Depends(get_session),
):
    """List available prompt templates."""
    from app.prompts.template_engine import TemplateEngine

    engine = TemplateEngine()
    templates = engine.list_templates()

    # Also include DB overrides
    stmt = select(ConfigOverride).where(
        ConfigOverride.config_type == "prompt",
        ConfigOverride.is_active.is_(True),
    )
    result = await session.execute(stmt)
    overridden = {o.config_key for o in result.scalars().all()}

    return [
        PromptTemplateResponse(
            name=t,
            content="(overridden)" if t in overridden else None,
        )
        for t in templates
    ]


@router.put("/prompts/{template_name}", response_model=PromptTemplateResponse)
async def update_prompt(
    template_name: str,
    request: PromptTemplateUpdateRequest,
    session: AsyncSession = Depends(get_session),
):
    """Override a prompt template."""
    stmt = select(ConfigOverride).where(
        ConfigOverride.config_type == "prompt",
        ConfigOverride.config_key == template_name,
    )
    result = await session.execute(stmt)
    override = result.scalar_one_or_none()

    if override:
        override.config_value = request.content
        override.is_active = True
    else:
        override = ConfigOverride(
            config_type="prompt",
            config_key=template_name,
            config_value=request.content,
            is_active=True,
        )
        session.add(override)

    await session.commit()
    logger.info("Prompt override saved: %s", template_name)
    return PromptTemplateResponse(name=template_name, content="(overridden)")
