"""Citation knowledge graph and judgment summarization endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db
from app.db import crud
from app.schemas.citation import CitationGraphResponse, CitationNode, CitationEdge, JudgmentSummaryResponse
from app.services.citation_graph.graph_service import CitationGraphService

router = APIRouter()


@router.get("/statute/{statute_id}/graph", response_model=CitationGraphResponse)
async def get_statute_citation_graph(
    statute_id: int, db: AsyncSession = Depends(get_db)
):
    """
    Returns citation graph for a statute:
    which judgments cite it, and how (interprets/applies/overrules/distinguishes).
    """
    statute = await crud.get_statute(db, statute_id)
    if not statute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Statute not found")

    citations = await crud.get_judgments_citing_statute(db, statute_id)
    nodes = [CitationNode(id=statute_id, node_type="statute", title=statute.title)]
    edges = []

    for cit in citations:
        judgment = await crud.get_judgment(db, cit.judgment_id)
        if judgment:
            nodes.append(
                CitationNode(
                    id=judgment.id,
                    node_type="judgment",
                    title=judgment.case_title or judgment.citation,
                    citation=judgment.citation,
                    year=judgment.year,
                )
            )
            edges.append(
                CitationEdge(
                    source_id=judgment.id,
                    target_id=statute_id,
                    citation_type=cit.citation_type,
                    section_reference=cit.section_reference,
                )
            )

    return CitationGraphResponse(nodes=nodes, edges=edges)


@router.get("/judgment/{judgment_id}", response_model=JudgmentSummaryResponse)
async def get_judgment_summary(judgment_id: int, db: AsyncSession = Depends(get_db)):
    """Returns structured judgment summary with statutes cited."""
    judgment = await crud.get_judgment(db, judgment_id)
    if not judgment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Judgment not found")

    citations = await crud.get_statutes_cited_by_judgment(db, judgment_id)
    statute_titles = []
    for cit in citations:
        s = await crud.get_statute(db, cit.statute_id)
        if s:
            title = s.short_title or s.title
            if cit.section_reference:
                title += f" ({cit.section_reference})"
            statute_titles.append(title)

    return JudgmentSummaryResponse(
        judgment_id=judgment.id,
        citation=judgment.citation,
        court=judgment.court,
        year=judgment.year,
        case_title=judgment.case_title,
        facts=judgment.facts,
        arguments_plaintiff=judgment.arguments_plaintiff,
        arguments_defendant=judgment.arguments_defendant,
        legal_reasoning=judgment.legal_reasoning,
        verdict=judgment.verdict,
        statutes_cited=statute_titles,
    )


@router.get("/judgments", response_model=list[dict])
async def list_judgments(
    court: str = None,
    year: int = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List court judgments with optional filters."""
    judgments = await crud.get_judgments(db, skip=skip, limit=limit, court=court, year=year)
    return [
        {
            "id": j.id,
            "citation": j.citation,
            "court": j.court,
            "year": j.year,
            "case_title": j.case_title,
            "summary_available": j.summary_generated,
        }
        for j in judgments
    ]
