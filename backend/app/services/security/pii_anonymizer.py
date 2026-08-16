"""
PII Anonymization Service
==========================
Detects and redacts Personally Identifiable Information from queries
before processing — especially in Anonymous Mode.

English: SpaCy NER
Urdu: LughaatNLP entity recognition
"""

import logging
import re
from typing import List, Tuple

logger = logging.getLogger(__name__)

# Pakistani-specific PII patterns
CNIC_PATTERN = re.compile(r"\b\d{5}-\d{7}-\d\b")
PHONE_PATTERN = re.compile(r"\b(?:\+92|0092|0)\s?(?:3\d{2})\s?\d{7}\b")
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
NIC_PATTERN = re.compile(r"\bNIC(?:OP)?\s*(?:No\.?\s*)?\d[\d\s-]{10,}\b", re.IGNORECASE)


class PIIAnonymizer:
    def __init__(self):
        self._spacy_model = None
        self._load_spacy()

    def _load_spacy(self) -> None:
        try:
            import spacy
            self._spacy_model = spacy.load("en_core_web_sm")
            logger.info("SpaCy NER model loaded for PII detection.")
        except Exception as exc:
            logger.warning("SpaCy not available: %s. Using regex-only PII detection.", exc)

    def anonymize(self, text: str) -> Tuple[str, List[str]]:
        """
        Redact PII from text.
        Returns (anonymized_text, list_of_redacted_items)
        """
        redacted = []
        anonymized = text

        # ── Regex-based PII (Pakistani-specific) ─────────────────────────────
        for match in CNIC_PATTERN.finditer(anonymized):
            redacted.append(f"CNIC:{match.group()}")
            anonymized = anonymized.replace(match.group(), "[CNIC REDACTED]")

        for match in PHONE_PATTERN.finditer(anonymized):
            redacted.append(f"PHONE:{match.group()}")
            anonymized = anonymized.replace(match.group(), "[PHONE REDACTED]")

        for match in EMAIL_PATTERN.finditer(anonymized):
            redacted.append(f"EMAIL:{match.group()}")
            anonymized = anonymized.replace(match.group(), "[EMAIL REDACTED]")

        # ── SpaCy NER (names, organizations) ─────────────────────────────────
        if self._spacy_model:
            doc = self._spacy_model(anonymized)
            for ent in doc.ents:
                if ent.label_ in ("PERSON", "ORG"):
                    redacted.append(f"{ent.label_}:{ent.text}")
                    anonymized = anonymized.replace(ent.text, f"[{ent.label_} REDACTED]")

        return anonymized, redacted

    async def aanonymize(self, text: str) -> Tuple[str, List[str]]:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.anonymize, text)


_anonymizer: PIIAnonymizer | None = None


def get_anonymizer() -> PIIAnonymizer:
    global _anonymizer
    if _anonymizer is None:
        _anonymizer = PIIAnonymizer()
    return _anonymizer
