from pydantic import BaseModel, Field

from app.models.finding import Finding


class PRInfo(BaseModel):
    """PR metadata from the proxy API."""

    project_key: str
    repo_slug: str
    pr_id: int
    title: str
    description: str = ""
    author: str = ""
    source_branch: str = ""
    target_branch: str = ""


class FileChange(BaseModel):
    """A single file change parsed from a unified diff."""

    file_path: str
    language: str = "cpp"
    old_path: str | None = None  # for renames
    is_new: bool = False
    is_deleted: bool = False
    diff_text: str = ""
    changed_lines: list[int] = Field(default_factory=list)  # line numbers in new file


class ReviewStrategy(BaseModel):
    """Which agents to activate, decided by Stage 1."""

    enabled_agents: list[str] = Field(default_factory=list)
    focus_areas: dict[str, list[str]] = Field(default_factory=dict)  # agent → file paths


class ReviewContext(BaseModel):
    """Shared data object passed through all pipeline stages."""

    # Input
    review_id: str
    pr_info: PRInfo
    file_changes: list[FileChange] = Field(default_factory=list)
    file_contents: dict[str, str] = Field(default_factory=dict)  # path → full content

    # Stage 1 output → Stage 2 input
    file_risk_levels: dict[str, str] = Field(default_factory=dict)  # path → high/medium/low
    review_strategy: ReviewStrategy = Field(default_factory=ReviewStrategy)

    # Stage 2 output → Stage 3 input
    agent_findings: dict[str, list[Finding]] = Field(default_factory=dict)  # agent → findings

    # Stage 3 output (final)
    final_findings: list[Finding] = Field(default_factory=list)
    pr_summary: str = ""
