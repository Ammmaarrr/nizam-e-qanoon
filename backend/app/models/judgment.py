"""Court judgment model."""

from datetime import date, datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class Judgment(Base):
    __tablename__ = "judgments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    # Citation in Pakistani format: e.g. "PLD 2022 SC 123" or "2023 SCMR 456"
    citation: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    citation_series: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )  # PLD | SCMR | YLR | MLD | CLC
    court: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )  # Supreme Court | Lahore High Court | etc.
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    case_title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    decision_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    bench: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Structured sections
    facts: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    arguments_plaintiff: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    arguments_defendant: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    legal_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verdict: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    full_text: Mapped[str] = mapped_column(Text, nullable=False)

    # AI-generated summary
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    summary_generated: Mapped[bool] = mapped_column(Boolean, default=False)

    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    vector_indexed: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
