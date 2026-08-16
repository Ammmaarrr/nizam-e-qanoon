"""
Bilingual CLIR Translation Service — NLLB-200
=============================================
Uses Meta's No Language Left Behind (NLLB-200) model fine-tuned on legal corpora
for cross-lingual information retrieval between Urdu and English.

Reference: NLLB Team, 2022 — "No Language Left Behind: Scaling Human-Centered
Machine Translation"

Language codes:
  Urdu:    urd_Arab  (Nastaliq script)
  English: eng_Latn
"""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class LegalTranslator:
    """
    NLLB-200 based legal-domain translator.
    Loaded lazily on first use to avoid startup delay.
    """

    def __init__(self):
        self._pipeline = None
        self._tokenizer = None
        self._model = None
        self._loaded = False

    def _load(self) -> None:
        if self._loaded:
            return

        from app.core.config import settings

        logger.info("Loading NLLB-200 translation model: %s", settings.TRANSLATION_MODEL)
        try:
            from transformers import pipeline as hf_pipeline, NllbTokenizer, AutoModelForSeq2SeqLM

            self._tokenizer = NllbTokenizer.from_pretrained(settings.TRANSLATION_MODEL)
            self._model = AutoModelForSeq2SeqLM.from_pretrained(settings.TRANSLATION_MODEL)
            self._loaded = True
            logger.info("NLLB-200 translation model loaded.")
        except Exception as exc:
            logger.error("Failed to load NLLB-200: %s. Using passthrough mode.", exc)
            self._loaded = True  # Mark loaded to avoid repeated attempts

    def _translate_sync(self, text: str, source_lang: str, target_lang: str) -> str:
        """Synchronous translation using NLLB-200."""
        if not self._model or not self._tokenizer:
            logger.warning("Translation model not available — returning original text.")
            return text

        from app.core.config import settings

        src_code = settings.SOURCE_LANG_URDU if source_lang == "ur" else settings.TARGET_LANG_ENGLISH
        tgt_code = settings.TARGET_LANG_ENGLISH if source_lang == "ur" else settings.SOURCE_LANG_URDU

        self._tokenizer.src_lang = src_code
        inputs = self._tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)

        forced_bos_token_id = self._tokenizer.lang_code_to_id[tgt_code]

        generated = self._model.generate(
            **inputs,
            forced_bos_token_id=forced_bos_token_id,
            max_new_tokens=512,
            num_beams=4,
            early_stopping=True,
        )

        translated = self._tokenizer.batch_decode(generated, skip_special_tokens=True)
        return translated[0] if translated else text

    async def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        Async translation. Offloads to thread pool to avoid blocking the event loop.

        Args:
            text: Text to translate
            source_lang: "en" or "ur"
            target_lang: "en" or "ur"

        Returns:
            Translated text (or original if same language or model unavailable)
        """
        if source_lang == target_lang:
            return text

        if not text.strip():
            return text

        # Lazy load
        if not self._loaded:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._load)

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._translate_sync, text, source_lang, target_lang
        )

    async def translate_urdu_to_english(self, text: str) -> str:
        return await self.translate(text, "ur", "en")

    async def translate_english_to_urdu(self, text: str) -> str:
        return await self.translate(text, "en", "ur")
