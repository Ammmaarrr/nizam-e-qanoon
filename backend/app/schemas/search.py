from typing import List, Optional
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000)
    language: str = Field(default="en", pattern="^(en|ur)$")
    category: Optional[str] = None
    search_type: str = Field(default="hybrid", pattern="^(bm25|semantic|hybrid)$")
    top_k: int = Field(default=10, ge=1, le=50)
    anonymous: bool = False


class SearchResult(BaseModel):
    id: str
    source_type: str        # "statute" | "judgment" | "procedure"
    title: str
    snippet: str
    relevance_score: float
    citation: Optional[str] = None
    category: Optional[str] = None
    url: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total: int
    search_type: str
    translated_query: Optional[str] = None  # if input was Urdu
