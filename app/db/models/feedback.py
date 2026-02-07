"""Feedback DB model."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import Base


class Feedback(Base):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(Integer, ForeignKey("reviews.id"), nullable=False)
    review_comment_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("review_comments.id"), nullable=True
    )
    feedback_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # approve, reject, suggestion
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    review: Mapped["Review"] = relationship(back_populates="feedbacks")  # noqa: F821
