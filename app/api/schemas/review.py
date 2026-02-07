"""API schemas for review endpoints."""

from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    project_key: str
    repo_slug: str
    pr_id: int
    config_overrides: dict | None = None


class ReviewResponse(BaseModel):
    review_id: str
    status: str = "pending"
    message: str = "Review started"


class FindingResponse(BaseModel):
    file_path: str
    line_number: int | None = None
    severity: str
    category: str
    title: str
    description: str
    suggestion: str | None = None
    confidence: float
    source_agent: str


class ReviewDetailResponse(BaseModel):
    review_id: str
    status: str
    pr_summary: str | None = None
    findings: list[FindingResponse] = Field(default_factory=list)
