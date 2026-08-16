from typing import List, Optional
from pydantic import BaseModel, Field


class QARequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=3000)
    language: str = Field(default="en", pattern="^(en|ur)$")
    anonymous: bool = False
    conversation_history: Optional[List[dict]] = None  # [{role, content}]


class SourceDocument(BaseModel):
    source_type: str          # statute | judgment | procedure
    title: str
    citation: Optional[str] = None
    section: Optional[str] = None
    snippet: str
    relevance_score: float


class QAResponse(BaseModel):
    question: str
    answer: str
    answer_language: str
    sources: List[SourceDocument]
    confidence: str           # "high" | "medium" | "low" | "insufficient_context"
    disclaimer: str
    anonymous: bool
