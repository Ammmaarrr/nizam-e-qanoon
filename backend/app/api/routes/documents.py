"""Court-ready document generation endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_anonymous_mode
from app.db import crud
from app.schemas.document import DocumentTypeInfo, DocumentGenerateRequest, DocumentGenerateResponse
from app.services.document_factory.factory import DocumentFactory

router = APIRouter()
_factory: DocumentFactory | None = None


def get_factory() -> DocumentFactory:
    global _factory
    if _factory is None:
        _factory = DocumentFactory()
    return _factory


DISCLAIMER = (
    "This document is generated for reference purposes. Please have it reviewed by "
    "a qualified Pakistani lawyer before submission to any court or authority. "
    "Stamp duty as per Stamp Act 1899 must be paid separately."
)


@router.get("/types", response_model=list[DocumentTypeInfo])
async def list_document_types(db: AsyncSession = Depends(get_db)):
    """List all available document types with their interview questions."""
    templates = await crud.get_all_document_templates(db)
    result = []
    for t in templates:
        result.append(
            DocumentTypeInfo(
                document_type=t.document_type,
                title_en=t.title_en,
                title_ur=t.title_ur,
                description=t.description,
                applicable_law=t.applicable_law,
                stamp_duty_note=t.stamp_duty_note,
                interview_questions=t.interview_questions,
            )
        )
    return result


@router.post("/generate", response_model=DocumentGenerateResponse)
async def generate_document(
    payload: DocumentGenerateRequest,
    anonymous: bool = Depends(get_anonymous_mode),
    db: AsyncSession = Depends(get_db),
):
    """
    Generate a court-ready PDF document.
    Uses LaTeX backend with Jinja2 template injection.
    Formatted per Pakistani Stamp Act 1899.
    """
    template = await crud.get_document_template(db, payload.document_type)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document type '{payload.document_type}' not found",
        )

    factory = get_factory()
    try:
        pdf_b64, filename = await factory.generate(
            template=template,
            variables=payload.variables,
            language=payload.language,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document generation failed: {exc}",
        ) from exc

    from datetime import datetime, timezone
    return DocumentGenerateResponse(
        document_type=payload.document_type,
        pdf_base64=pdf_b64,
        filename=filename,
        generated_at=datetime.now(timezone.utc).isoformat(),
        disclaimer=DISCLAIMER,
    )
