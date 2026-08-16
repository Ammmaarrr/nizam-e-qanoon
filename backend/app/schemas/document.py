from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class DocumentTypeInfo(BaseModel):
    document_type: str
    title_en: str
    title_ur: Optional[str]
    description: Optional[str]
    applicable_law: Optional[str]
    stamp_duty_note: Optional[str]
    interview_questions: List[dict]


class DocumentGenerateRequest(BaseModel):
    document_type: str
    variables: Dict[str, Any]
    language: str = "en"
    anonymous: bool = False


class DocumentGenerateResponse(BaseModel):
    document_type: str
    pdf_base64: str          # base64-encoded PDF bytes
    filename: str
    generated_at: str
    disclaimer: str
