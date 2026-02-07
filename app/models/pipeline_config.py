from pydantic import BaseModel, Field


class AgentConfig(BaseModel):
    """Configuration for a single review agent."""

    name: str
    model: str  # references an LLM endpoint ID
    prompt_template: str  # Jinja2 template filename
    enabled: bool = True
    max_files_per_call: int = 5


class StageConfig(BaseModel):
    """Configuration for a pipeline stage."""

    name: str
    type: str  # "single" or "parallel"
    agent: AgentConfig | None = None  # for type="single"
    agents: list[AgentConfig] = Field(default_factory=list)  # for type="parallel"
    file_filter: str | None = None  # e.g., "high_risk_only"


class LLMEndpointConfig(BaseModel):
    """Configuration for an LLM API endpoint."""

    id: str
    name: str
    base_url: str
    api_key_env: str  # env var name holding the API key
    model: str  # model name to send in API requests
    max_concurrency: int = 5
    timeout_seconds: int = 120


class PipelineConfig(BaseModel):
    """Top-level pipeline configuration."""

    stages: list[StageConfig] = Field(default_factory=list)


class LLMEndpointsConfig(BaseModel):
    """Collection of LLM endpoints."""

    endpoints: list[LLMEndpointConfig] = Field(default_factory=list)
