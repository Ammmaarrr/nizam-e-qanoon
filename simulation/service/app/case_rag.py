from __future__ import annotations

import re
from dataclasses import dataclass

from .packet import CasePacket


@dataclass(frozen=True)
class RecordChunk:
    case_id: str
    reference_id: str
    section: str
    text: str


class CaseRag:
    """Small immutable retrieval index for one loaded case packet."""

    _record_refs = (
        "record.death", "record.motive", "record.cdr", "record.cctv", "record.recovery", "record.identification",
        "record.absences", "record.trial_finding", "record.appeal_grounds", "record.state_position",
    )
    _synonyms = {
        "see": {"identify", "identification", "lighting", "face", "sana"},
        "clearly": {"identify", "identification", "lighting", "face"},
        "recognize": {"identify", "identification", "face", "lighting"},
        "recognise": {"identify", "identification", "face", "lighting"},
        "face": {"identify", "identification", "lighting"},
        "phone": {"cdr", "tower", "mobile"},
        "cdr": {"phone", "tower", "mobile"},
        "call": {"cdr", "tower", "mobile"},
        "camera": {"cctv", "sedan", "driver"},
        "car": {"cctv", "sedan", "driver"},
        "knife": {"recovery", "storeroom", "fingerprints", "blood"},
    }
    _stopwords = {"a", "an", "and", "are", "be", "can", "could", "did", "do", "does", "for", "how", "i", "in", "is", "it", "of", "or", "the", "to", "was", "were", "what", "where", "who", "why", "you"}

    def __init__(self, packet: CasePacket) -> None:
        self.case_id = packet.case_id
        self.chunks = tuple(self._build(packet))

    @staticmethod
    def _lines(text: str) -> list[str]:
        return [line.strip(" -\t") for line in text.splitlines() if line.strip() and not line.startswith("#")]

    def _build(self, packet: CasePacket) -> list[RecordChunk]:
        chunks = [RecordChunk(packet.case_id, "case.scope", "case overview", " ".join(self._lines(packet.overview)))]
        record_lines = [line.strip()[2:] for line in packet.record.splitlines() if line.strip().startswith("- ")]
        for index, line in enumerate(record_lines):
            reference_id = self._record_refs[min(index, len(self._record_refs) - 1)]
            chunks.append(RecordChunk(packet.case_id, reference_id, "agreed record", line))
        active_reference = None
        section_lines: list[str] = []
        headings = {"trial finding": "record.trial_finding", "grounds of appeal": "record.appeal_grounds", "state position": "record.state_position"}
        for raw_line in packet.record.splitlines() + ["## END"]:
            if raw_line.startswith("## "):
                if active_reference and section_lines:
                    chunks.append(RecordChunk(packet.case_id, active_reference, "agreed record", " ".join(section_lines)))
                active_reference = headings.get(raw_line[3:].casefold())
                section_lines = []
            elif active_reference and raw_line.strip():
                section_lines.append(raw_line.strip(" -\t"))
        for issue in packet.issues.values():
            chunks.append(RecordChunk(packet.case_id, f"issue.{issue['id']}", "disputed issue", " ".join([issue["question"], *issue["evidentiary_limits"]])))
        for reference_id, text in (
            ("record.cdr", "Mobile CDR summary: Ahmed's phone connected to a broad-area tower between 7:58 p.m. and 8:42 p.m.; it does not place him inside Bilal's office."),
            ("record.cctv", "CCTV still description: a dark sedan entered at 8:06 p.m. and left at 8:39 p.m.; neither registration nor driver is visible."),
            ("record.recovery", "Knife recovery report: recovered from a shared storeroom; human blood was not identified as the deceased's and no usable fingerprints were recovered."),
        ):
            chunks.append(RecordChunk(packet.case_id, reference_id, "available evidence", text))
        return chunks

    @staticmethod
    def _terms(text: str) -> set[str]:
        return {term for term in re.findall(r"[a-z0-9]+", text.casefold()) if term not in CaseRag._stopwords}

    def retrieve(self, case_id: str, question: str, top_k: int = 3) -> tuple[list[RecordChunk], bool]:
        if case_id != self.case_id:
            raise ValueError("retrieval requested for a case outside this index")
        query_terms = self._terms(question)
        expanded = set(query_terms)
        for term in query_terms:
            expanded.update(self._synonyms.get(term, set()))
        ranked = []
        for chunk in self.chunks:
            terms = self._terms(chunk.text)
            score = len(query_terms & terms) * 3 + len(expanded & terms)
            ranked.append((score, chunk))
        ranked.sort(key=lambda item: item[0], reverse=True)
        relevant = [chunk for score, chunk in ranked if score > 0][:top_k]
        # The overview is a case-scoped citation for an explicit unsupported answer, never a source of facts.
        return (relevant, True) if relevant else ([self.chunks[0]], False)
