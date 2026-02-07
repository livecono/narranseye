"""API schemas for feedback endpoints."""

from pydantic import BaseModel


class FeedbackRequest(BaseModel):
    review_id: str
    review_comment_id: int | None = None
    feedback_type: str  # approve, reject, suggestion
    message: str | None = None


class FeedbackResponse(BaseModel):
    id: int
    review_id: str
    feedback_type: str
    message: str | None = None
