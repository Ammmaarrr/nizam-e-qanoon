"""Translation endpoint — Urdu ↔ English via NLLB-200."""

from pydantic import BaseModel, Field
from fastapi import APIRouter
from app.services.translation.translator import LegalTranslator

router = APIRouter()
_translator: LegalTranslator | None = None


def get_translator() -> LegalTranslator:
    global _translator
    if _translator is None:
        _translator = LegalTranslator()
    return _translator


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    source_lang: str = Field(..., pattern="^(en|ur)$")
    target_lang: str = Field(..., pattern="^(en|ur)$")


class TranslateResponse(BaseModel):
    original: str
    translated: str
    source_lang: str
    target_lang: str


@router.post("/", response_model=TranslateResponse)
async def translate_text(payload: TranslateRequest):
    """Translate legal text between English and Urdu using NLLB-200."""
    translator = get_translator()
    translated = await translator.translate(
        text=payload.text,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
    )
    return TranslateResponse(
        original=payload.text,
        translated=translated,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
    )
