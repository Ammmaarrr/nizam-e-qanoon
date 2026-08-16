"""
OCR Service
===========
Processes physical legal documents captured via smartphone camera.

English documents: Tesseract 5
Urdu Nastaliq script: UTRNet (ICDAR 2023)

Supports the multimodal image ingestion feature (R&D / stretch goal).
"""

import asyncio
import base64
import io
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class OCRService:
    def __init__(self):
        self._tesseract_available = self._check_tesseract()

    def _check_tesseract(self) -> bool:
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            logger.warning("Tesseract not available. OCR features will be limited.")
            return False

    def extract_text_english(self, image_bytes: bytes) -> str:
        """Extract English text from image using Tesseract 5."""
        if not self._tesseract_available:
            return ""
        try:
            import pytesseract
            from PIL import Image
            image = Image.open(io.BytesIO(image_bytes))
            text = pytesseract.image_to_string(image, lang="eng")
            return text.strip()
        except Exception as exc:
            logger.error("Tesseract OCR failed: %s", exc)
            return ""

    def extract_text_urdu(self, image_bytes: bytes) -> str:
        """
        Extract Urdu Nastaliq text from image.
        Primary: Tesseract with Urdu language pack
        Fallback: UTRNet integration (when available)
        """
        if not self._tesseract_available:
            return ""
        try:
            import pytesseract
            from PIL import Image
            image = Image.open(io.BytesIO(image_bytes))
            # Try Urdu language pack
            text = pytesseract.image_to_string(image, lang="urd")
            return text.strip()
        except Exception:
            # Fallback to UTRNet (ICDAR 2023) if available
            return self._utrnet_extract(image_bytes)

    def _utrnet_extract(self, image_bytes: bytes) -> str:
        """
        UTRNet Urdu text recognition (ICDAR 2023).
        Requires UTRNet model to be installed separately.
        """
        try:
            # UTRNet integration point — install utrnet package separately
            # from utrnet import UTRNet
            # model = UTRNet()
            # return model.predict(image_bytes)
            logger.warning("UTRNet not installed. See https://github.com/abdur75648/UTRNet-ICDAR2023")
            return ""
        except Exception as exc:
            logger.error("UTRNet failed: %s", exc)
            return ""

    def extract_text_auto(self, image_bytes: bytes, hint_language: str = "en") -> str:
        """
        Automatically detect and extract text.
        Uses language hint to choose appropriate OCR engine.
        """
        if hint_language == "ur":
            return self.extract_text_urdu(image_bytes)
        return self.extract_text_english(image_bytes)

    async def aextract(self, image_bytes: bytes, language: str = "en") -> str:
        """Async wrapper for OCR extraction."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.extract_text_auto, image_bytes, language)


_ocr: OCRService | None = None


def get_ocr() -> OCRService:
    global _ocr
    if _ocr is None:
        _ocr = OCRService()
    return _ocr
