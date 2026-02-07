"""Feedback API endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.feedback import FeedbackRequest, FeedbackResponse
from app.db.models.feedback import Feedback
from app.db.models.review import Review
from app.db.session import get_session
from app.utils.logging import get_logger

router = APIRouter(prefix="/api/v1/feedback", tags=["feedback"])
logger = get_logger("api.feedback")


@router.post("", response_model=FeedbackResponse, status_code=201)
async def create_feedback(
    request: FeedbackRequest,
    session: AsyncSession = Depends(get_session),
):
    """Submit feedback on a review or specific comment."""
    # Validate review exists
    stmt = select(Review).where(Review.review_uuid == request.review_id)
    result = await session.execute(stmt)
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    feedback = Feedback(
        review_id=review.id,
        review_comment_id=request.review_comment_id,
        feedback_type=request.feedback_type,
        message=request.message,
    )
    session.add(feedback)
    await session.commit()
    await session.refresh(feedback)

    logger.info("Feedback created: review=%s type=%s", request.review_id, request.feedback_type)
    return FeedbackResponse(
        id=feedback.id,
        review_id=request.review_id,
        feedback_type=feedback.feedback_type,
        message=feedback.message,
    )
