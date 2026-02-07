"""Review API endpoints."""

import json
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.review import (
    FindingResponse,
    ReviewDetailResponse,
    ReviewRequest,
    ReviewResponse,
)
from app.db.models.pr import PullRequest
from app.db.models.review import Review
from app.db.models.review_comment import ReviewComment
from app.db.session import get_session
from app.utils.logging import get_logger

router = APIRouter(prefix="/api/v1/reviews", tags=["reviews"])
logger = get_logger("api.review")


async def _run_review_background(
    review_uuid: str,
    project_key: str,
    repo_slug: str,
    pr_id: int,
    config_overrides: dict | None,
) -> None:
    """Run the full review pipeline in the background."""
    from app.db.session import async_session_factory
    from app.main import get_orchestrator

    orchestrator = get_orchestrator()
    async with async_session_factory() as session:
        # Update status to processing
        stmt = select(Review).where(Review.review_uuid == review_uuid)
        result = await session.execute(stmt)
        review = result.scalar_one_or_none()
        if not review:
            logger.error("Review %s not found", review_uuid)
            return

        review.status = "processing"
        await session.commit()

        try:
            context = await orchestrator.run_review(project_key, repo_slug, pr_id, config_overrides)

            # Save findings to DB
            for finding in context.final_findings:
                comment = ReviewComment(
                    review_id=review.id,
                    file_path=finding.file_path,
                    line_number=finding.line_number,
                    comment_type="inline" if finding.line_number else "file",
                    severity=finding.severity,
                    category=finding.category,
                    title=finding.title,
                    content=finding.description,
                    suggestion=finding.suggestion,
                    confidence=finding.confidence,
                    source_agent=finding.source_agent,
                )
                session.add(comment)

            review.status = "completed"
            review.pr_summary = context.pr_summary
            review.completed_at = datetime.utcnow()
            await session.commit()
            logger.info(
                "Review %s completed with %d findings",
                review_uuid,
                len(context.final_findings),
            )

        except Exception:
            logger.exception("Review %s failed", review_uuid)
            review.status = "failed"
            await session.commit()


@router.post("", response_model=ReviewResponse, status_code=202)
async def create_review(
    request: ReviewRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
):
    """Start a new code review for a PR."""
    # Get or create PullRequest record
    stmt = select(PullRequest).where(
        PullRequest.project_key == request.project_key,
        PullRequest.repo_slug == request.repo_slug,
        PullRequest.pr_id == request.pr_id,
    )
    result = await session.execute(stmt)
    pr = result.scalar_one_or_none()
    if not pr:
        pr = PullRequest(
            project_key=request.project_key,
            repo_slug=request.repo_slug,
            pr_id=request.pr_id,
        )
        session.add(pr)
        await session.flush()

    # Create review record
    import uuid

    review_uuid = str(uuid.uuid4())
    review = Review(
        review_uuid=review_uuid,
        pull_request_id=pr.id,
        status="pending",
        pipeline_config_snapshot=json.dumps(request.config_overrides)
        if request.config_overrides
        else None,
    )
    session.add(review)
    await session.commit()

    # Start background review
    background_tasks.add_task(
        _run_review_background,
        review_uuid,
        request.project_key,
        request.repo_slug,
        request.pr_id,
        request.config_overrides,
    )

    return ReviewResponse(review_id=review_uuid, status="pending")


@router.get("/{review_id}", response_model=ReviewDetailResponse)
async def get_review(
    review_id: str,
    session: AsyncSession = Depends(get_session),
):
    """Get review status and findings."""
    stmt = select(Review).where(Review.review_uuid == review_id)
    result = await session.execute(stmt)
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    findings: list[FindingResponse] = []
    if review.status == "completed":
        stmt = select(ReviewComment).where(ReviewComment.review_id == review.id)
        result = await session.execute(stmt)
        for comment in result.scalars().all():
            findings.append(
                FindingResponse(
                    file_path=comment.file_path,
                    line_number=comment.line_number,
                    severity=comment.severity,
                    category=comment.category,
                    title=comment.title,
                    description=comment.content,
                    suggestion=comment.suggestion,
                    confidence=comment.confidence,
                    source_agent=comment.source_agent,
                )
            )

    return ReviewDetailResponse(
        review_id=review.review_uuid,
        status=review.status,
        pr_summary=review.pr_summary,
        findings=findings,
    )
