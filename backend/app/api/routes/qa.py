"""
Legal Q&A endpoint — RAG pipeline with strict anti-hallucination enforcement.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_anonymous_mode
from app.schemas.qa import QARequest, QAResponse
from app.services.rag.qa_pipeline import QAPipeline

router = APIRouter()
_qa_pipeline: QAPipeline | None = None


def get_qa_pipeline() -> QAPipeline:
    global _qa_pipeline
    if _qa_pipeline is None:
        _qa_pipeline = QAPipeline()
    return _qa_pipeline


DISCLAIMER = (
    "This response is for informational purposes only and does not constitute legal advice. "
    "For specific legal matters, please consult a qualified Pakistani lawyer. "
    "Nizam-e-Qanoon does not establish an attorney-client relationship."
)


@router.post("/ask", response_model=QAResponse)
async def ask_legal_question(
    payload: QARequest,
    anonymous: bool = Depends(get_anonymous_mode),
    db: AsyncSession = Depends(get_db),
):
    """
    Anti-hallucination legal Q&A.

    Architecture:
    1. Translate Urdu query → English (if needed)
    2. Hybrid retrieval (BM25 + semantic)
    3. Cross-Encoder reranking
    4. Relevance threshold gate — if no chunk scores above threshold,
       return "insufficient context" without LLM generation
    5. LoRA fine-tuned LLM answers ONLY from retrieved chunks
    6. Answer translated back to Urdu (if requested)
    7. If anonymous=True, nothing is logged to persistent storage
    """
    pipeline = get_qa_pipeline()
    response = await pipeline.answer(
        question=payload.question,
        language=payload.language,
        anonymous=payload.anonymous or anonymous,
        conversation_history=payload.conversation_history or [],
    )
    response.disclaimer = DISCLAIMER
    return response
