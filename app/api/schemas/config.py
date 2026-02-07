"""API schemas for config endpoints."""

from pydantic import BaseModel


class PipelineConfigResponse(BaseModel):
    config: dict


class PipelineConfigUpdateRequest(BaseModel):
    config: dict


class LLMEndpointResponse(BaseModel):
    id: str
    name: str
    base_url: str
    model: str
    max_concurrency: int
    timeout_seconds: int


class LLMEndpointCreateRequest(BaseModel):
    id: str
    name: str
    base_url: str
    api_key_env: str
    model: str
    max_concurrency: int = 5
    timeout_seconds: int = 120


class PromptTemplateResponse(BaseModel):
    name: str
    content: str | None = None


class PromptTemplateUpdateRequest(BaseModel):
    content: str
