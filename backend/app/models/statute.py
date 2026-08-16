"""Statute model — stores Pakistani legislation."""

from datetime import date, datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class Statute(Base):
    __tablename__ = "statutes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    short_title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    statute_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    enactment_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    enactment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    category: Mapped[str] = mapped_column(
        String(100), nullable=False, default="General",
        index=True,
        # e.g. Criminal, Civil, Family, Labour, Constitutional, Commercial, Property
    )
    full_text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en")  # "en" or "ur"
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_amended: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    amendment_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vector_indexed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
