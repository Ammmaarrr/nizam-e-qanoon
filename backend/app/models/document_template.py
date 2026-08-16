"""Document template model for court-ready PDF generation."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class DocumentTemplate(Base):
    __tablename__ = "document_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_type: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True, index=True
    )
    # rental_agreement | affidavit | power_of_attorney | nikah_deed |
    # divorce_deed | succession_application | consumer_complaint

    title_en: Mapped[str] = mapped_column(String(300), nullable=False)
    title_ur: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # LaTeX template string with Jinja2 placeholders
    latex_template: Mapped[str] = mapped_column(Text, nullable=False)

    # JSON: list of {"name": str, "label": str, "type": str, "required": bool, "placeholder": str}
    variables: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)

    # JSON: interview questions to extract variables
    # [{"question": str, "variable": str, "input_type": str, "options": [...]}]
    interview_questions: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)

    applicable_law: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    stamp_duty_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
