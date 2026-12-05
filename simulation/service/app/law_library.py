"""Read-only RAG adapter for the supplied Nizam-e-Qanoon legal library.

This is deliberately retrieval-only.  A retrieved provision is research material,
not an automatically approved authority for the fictional appeal.  A reviewer must
put any proposition used in court into that case's packet before the model can cite it.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
from urllib.parse import urlparse
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


class LawLibraryUnavailable(RuntimeError):
    """The local corpus service cannot be read; callers must not substitute web law."""


@dataclass(frozen=True)
class LawSource:
    provision_id: str
    instrument_id: str
    title: str
    section: str
    text: str
    source_url: str | None
    source_hash: str
    jurisdiction: str
    status: str
    as_of: str
    notice: str


class LawLibraryRag:
    """Fetch exact, provenance-carrying provision text from one configured corpus only."""

    def __init__(self, base_url: str, timeout_seconds: float = 15) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("NQ_LAW_LIBRARY_URL must be an absolute HTTP(S) URL without credentials")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def _get(self, path: str, params: dict[str, object] | None = None) -> dict:
        query = f"?{urlencode(params)}" if params else ""
        try:
            def fetch() -> dict:
                with urlopen(f"{self.base_url}{path}{query}", timeout=self.timeout_seconds) as response:  # nosec B310: base URL is an operator setting
                    return json.load(response)
            payload = await asyncio.to_thread(fetch)
        except (HTTPError, URLError, OSError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            raise LawLibraryUnavailable("The configured legal corpus is unavailable; no outside law was used.") from exc
        if not isinstance(payload, dict):
            raise LawLibraryUnavailable("The configured legal corpus returned an invalid response.")
        return payload

    async def search(self, query: str, limit: int = 4) -> list[LawSource]:
        query = query.strip()
        if len(query) < 2:
            return []
        if not 1 <= limit <= 10:
            raise ValueError("limit must be between 1 and 10")
        page = await self._get("/v1/law/search", {"q": query, "limit": min(limit * 2, 20)})
        candidates: list[tuple[dict, dict]] = []
        for hit in page.get("items", []):
            if not isinstance(hit, dict) or not isinstance(hit.get("instrument"), dict):
                continue
            for unit in hit.get("units", []):
                if isinstance(unit, dict) and unit.get("id"):
                    candidates.append((hit["instrument"], unit))
                    if len(candidates) == limit:
                        break
            if len(candidates) == limit:
                break
        payloads = await asyncio.gather(*(self._get(f"/v1/law/provisions/{unit['id']}/text") for _, unit in candidates))
        sources: list[LawSource] = []
        for (instrument, unit), payload in zip(candidates, payloads):
            item = payload.get("item")
            if not isinstance(item, dict):
                continue
            # The library serves a unit's words in `nodes` (the unit and its sub-units, in printed order).
            nodes = [node for node in payload.get("nodes") or [] if isinstance(node, dict)]
            text = chr(10).join(" ".join(str(part) for part in (node.get("label") if node.get("depth") else None,
                                                           node.get("text_en") or node.get("text_ur")) if part)
                             for node in nodes if node.get("text_en") or node.get("text_ur"))
            text = text or item.get("text_en") or item.get("text_ur") or ""
            if not isinstance(text, str) or not text.strip():
                continue
            sources.append(LawSource(
                provision_id=str(unit["id"]), instrument_id=str(instrument.get("id", "")), title=str(instrument.get("title") or "Untitled instrument"),
                section=" ".join(part for part in (str(unit.get("kind") or "").title(), str(unit.get("label") or ""), str(unit.get("heading") or "")) if part),
                text=text[:4000], source_url=instrument.get("source_url"), source_hash=str(instrument.get("source_hash") or ""),
                jurisdiction=str(instrument.get("jurisdiction") or ""), status=str(instrument.get("status") or ""),
                as_of=str(payload.get("as_of") or page.get("as_of") or ""), notice=str(payload.get("notice") or page.get("notice") or ""),
            ))
        return sources
