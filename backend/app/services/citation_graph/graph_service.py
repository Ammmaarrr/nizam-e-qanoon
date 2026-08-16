"""
Citation Knowledge Graph Service
=================================
PostgreSQL-based graph linking statutes to Supreme Court/High Court precedent.
Enables stare decisis analysis and historical judicial interpretation retrieval.
"""

import logging
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.models.citation import StatuteJudgmentCitation, JudgmentJudgmentCitation
from app.models.statute import Statute
from app.models.judgment import Judgment

logger = logging.getLogger(__name__)


class CitationGraphService:
    """
    Traverses the citation network to find:
    - All judgments interpreting a statute (and how)
    - All statutes cited in a judgment
    - Precedent chains (judgment → judgment)
    - Stare decisis analysis
    """

    async def get_statute_precedent_network(
        self, db: AsyncSession, statute_id: int, depth: int = 2
    ) -> dict:
        """
        Get the full precedent network for a statute up to `depth` hops.
        Returns a graph representation suitable for visualization.
        """
        statute = await db.get(Statute, statute_id)
        if not statute:
            return {"nodes": [], "edges": []}

        nodes = {f"s_{statute_id}": {
            "id": f"s_{statute_id}",
            "type": "statute",
            "title": statute.title,
            "year": statute.enactment_year,
        }}
        edges = []

        # Find all judgments citing this statute
        cit_result = await db.execute(
            select(StatuteJudgmentCitation).where(
                StatuteJudgmentCitation.statute_id == statute_id
            )
        )
        citations = cit_result.scalars().all()

        for cit in citations:
            judgment = await db.get(Judgment, cit.judgment_id)
            if judgment:
                j_key = f"j_{judgment.id}"
                nodes[j_key] = {
                    "id": j_key,
                    "type": "judgment",
                    "title": judgment.case_title or judgment.citation,
                    "citation": judgment.citation,
                    "court": judgment.court,
                    "year": judgment.year,
                }
                edges.append({
                    "source": j_key,
                    "target": f"s_{statute_id}",
                    "type": cit.citation_type,
                    "section": cit.section_reference,
                })

                # Depth 2: find judgments citing this judgment
                if depth >= 2:
                    jj_result = await db.execute(
                        select(JudgmentJudgmentCitation).where(
                            JudgmentJudgmentCitation.cited_judgment_id == judgment.id
                        )
                    )
                    jj_citations = jj_result.scalars().all()
                    for jj in jj_citations:
                        citing = await db.get(Judgment, jj.citing_judgment_id)
                        if citing:
                            c_key = f"j_{citing.id}"
                            if c_key not in nodes:
                                nodes[c_key] = {
                                    "id": c_key,
                                    "type": "judgment",
                                    "title": citing.case_title or citing.citation,
                                    "citation": citing.citation,
                                    "court": citing.court,
                                    "year": citing.year,
                                }
                            edges.append({
                                "source": c_key,
                                "target": j_key,
                                "type": jj.citation_type,
                                "section": None,
                            })

        return {"nodes": list(nodes.values()), "edges": edges}

    async def extract_citations_from_judgment(
        self, db: AsyncSession, judgment_id: int, judgment_text: str
    ) -> List[dict]:
        """
        Extract statute citations from judgment text using regex patterns.
        Returns list of found statute references for graph edge creation.
        """
        import re

        # Pakistani statute citation patterns
        patterns = [
            r"Section\s+(\d+[A-Z]?)\s+of\s+the\s+([A-Z][^.]+?(?:Act|Code|Ordinance|Order)\s+\d{4})",
            r"Article\s+(\d+[A-Z]?)\s+of\s+the\s+Constitution",
            r"under\s+(?:the\s+)?([A-Z][^.]+?(?:Act|Code|Ordinance)\s+\d{4})",
        ]

        found = []
        for pattern in patterns:
            matches = re.findall(pattern, judgment_text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    found.append({"section": match[0], "statute": match[1] if len(match) > 1 else ""})
                else:
                    found.append({"section": "", "statute": match})

        return found
