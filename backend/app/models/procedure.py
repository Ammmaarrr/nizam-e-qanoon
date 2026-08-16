"""Procedural guidance model."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class ProceduralGuide(Base):
    __tablename__ = "procedural_guides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    action_type: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    # e.g. "file_fir", "habeas_corpus", "divorce_dmma", "property_transfer",
    #      "succession_certificate", "consumer_complaint"
    title_en: Mapped[str] = mapped_column(String(300), nullable=False)
    title_ur: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_ur: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # JSON: list of {"step": int, "title": str, "description": str, "required_docs": [...]}
    steps: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)

    # JSON: list of {"name": str, "url": str, "description": str}
    official_portals: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)

    # JSON: list of statute IDs
    applicable_statute_ids: Mapped[dict] = mapped_column(JSON, nullable=False, default=list)

    category: Mapped[str] = mapped_column(String(100), nullable=False, default="General")
    vector_indexed: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
