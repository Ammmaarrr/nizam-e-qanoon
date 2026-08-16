"""Citation knowledge graph edges."""

from datetime import datetime, timezone
from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
import enum
from app.db.session import Base


class CitationType(str, enum.Enum):
    INTERPRETS = "interprets"
    APPLIES = "applies"
    OVERRULES = "overrules"
    DISTINGUISHES = "distinguishes"
    FOLLOWS = "follows"
    APPROVED = "approved"


class StatuteJudgmentCitation(Base):
    """Edge: Judgment → Statute (judgment cites / interprets a statute)."""
    __tablename__ = "statute_judgment_citations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    judgment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("judgments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    statute_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("statutes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    citation_type: Mapped[CitationType] = mapped_column(
        Enum(CitationType), nullable=False, default=CitationType.APPLIES
    )
    section_reference: Mapped[str] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class JudgmentJudgmentCitation(Base):
    """Edge: Judgment → Judgment (precedent network)."""
    __tablename__ = "judgment_judgment_citations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    citing_judgment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("judgments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cited_judgment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("judgments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    citation_type: Mapped[CitationType] = mapped_column(
        Enum(CitationType), nullable=False, default=CitationType.FOLLOWS
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
