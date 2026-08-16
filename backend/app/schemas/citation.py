from typing import List, Optional
from pydantic import BaseModel


class CitationNode(BaseModel):
    id: int
    node_type: str           # "statute" | "judgment"
    title: str
    citation: Optional[str] = None
    year: Optional[int] = None


class CitationEdge(BaseModel):
    source_id: int
    target_id: int
    citation_type: str
    section_reference: Optional[str] = None


class CitationGraphResponse(BaseModel):
    nodes: List[CitationNode]
    edges: List[CitationEdge]


class JudgmentSummaryResponse(BaseModel):
    judgment_id: int
    citation: str
    court: str
    year: int
    case_title: Optional[str]
    facts: Optional[str]
    arguments_plaintiff: Optional[str]
    arguments_defendant: Optional[str]
    legal_reasoning: Optional[str]
    verdict: Optional[str]
    statutes_cited: List[str]
