from typing import Literal

from pydantic import BaseModel, Field


class Finding(BaseModel):
    """A single review finding (issue/comment) produced by an agent."""

    file_path: str
    line_number: int | None = None  # None means file-level comment
    severity: Literal["critical", "warning", "suggestion", "nitpick"]
    category: Literal[
        "bug",
        "memory",
        "concurrency",
        "performance",
        "security",
        "style",
        "ssd_domain",
    ]
    title: str
    description: str
    suggestion: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_agent: str
