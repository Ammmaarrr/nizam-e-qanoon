from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from .models import AgentReplyData, ConsistencyCheckData, ScoreItem, ScorecardData, StateReplyData, WitnessReplyData


class LLMUnavailable(RuntimeError):
    """The requested model response could not be obtained or validated."""


@dataclass(frozen=True)
class LLMResult:
    data: BaseModel
    model: str
    digest: str


class LLMClient(ABC):
    mode: str
    provider: str

    @abstractmethod
    async def ready(self) -> tuple[bool, str | None, str]: ...

    @abstractmethod
    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult: ...


class OllamaClient(LLMClient):
    mode = "live"
    provider = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float, expected_digest: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.expected_digest = expected_digest

    async def ready(self) -> tuple[bool, str | None, str]:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
            models = response.json().get("models", [])
            selected = next((item for item in models if item.get("name") == self.model), None)
            if not selected:
                return False, None, f"Ollama is running but model {self.model!r} is not installed"
            digest = selected.get("digest")
            if self.expected_digest and digest != self.expected_digest:
                return False, digest, "installed model digest does not match the frozen configuration"
            return True, digest, "Ollama and selected model are ready"
        except (httpx.HTTPError, ValueError) as exc:
            return False, None, f"Ollama is unavailable: {exc}"

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        ready, digest, detail = await self.ready()
        if not ready or not digest:
            raise LLMUnavailable(detail)
        body = {
            "model": self.model,
            "stream": False,
            "think": False,
            "format": schema.model_json_schema(),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "options": payload["generation"],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=body)
                response.raise_for_status()
            content = response.json()["message"]["content"]
            return LLMResult(schema.model_validate_json(content), self.model, digest)
        except (httpx.HTTPError, KeyError, ValueError, ValidationError) as exc:
            raise LLMUnavailable(f"Ollama response failed validation: {type(exc).__name__}: {exc}") from exc


class LocalOnlyGuard(LLMClient):
    """Stands in for a cloud client on a case that holds a real client's facts: every model call is refused, so nothing
    from the case leaves this machine. The deterministic parts of the case diary (register coverage, packet limits, record
    reasons) still work; judge and State-counsel turns need the local model (NQ_LLM_MODE=ollama)."""
    mode = "live"
    REASON = "This practice case holds a real client's facts, so it runs only on the local model; restart the service with NQ_LLM_MODE=ollama."

    def __init__(self, wrapped: LLMClient) -> None:
        self.provider = wrapped.provider; self.model = getattr(wrapped, "model", "cloud")

    async def ready(self) -> tuple[bool, str | None, str]:
        return False, None, self.REASON

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        raise LLMUnavailable(self.REASON)


class ScriptedClient(LLMClient):
    mode = "scripted"
    provider = "scripted"
    banner = "SCRIPTED DEMONSTRATION — NOT LIVE AI"

    async def ready(self) -> tuple[bool, str | None, str]:
        return True, "scripted-demo", self.banner

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        del system
        if schema is ScorecardData:
            student_turns = [turn["text"] for turn in payload["transcript"] if turn["speaker"] == "student"]
            quote = student_turns[-1] if student_turns else "No student submission was recorded."
            data = ScorecardData(items=[ScoreItem(
                transcript_quote=quote,
                issue="Connect each submission to a decisive appellate issue.",
                explanation="The court must test the claimed evidentiary link against the fixed record and standing burden.",
                reference_id="SC-NAVEED-2021",
                improvement="Name the missing link, quote the relevant record fact, and state the precise appellate relief requested.",
            )])
        elif schema is StateReplyData:
            data = StateReplyData(speaker="state_counsel", argument_id="cumulative_subject_to_links")
        elif schema.__name__ == "CaseStateReplyData":
            # User-built case: the case's own State argument whose when_to_use shares most words with the submission.
            words = lambda text: set(re.findall(r"[a-z]{4,}", text.casefold()))
            submission = words(payload.get("latest_student_submission", ""))
            chosen = max(payload["allowed_state_arguments"], key=lambda item: len(words(item["when_to_use"]) & submission))
            data = schema.model_validate({"speaker": "state_counsel", "argument_id": chosen["id"]})
        elif schema.__name__ == "ReasonsData":
            # Deterministic demo reasons: each finding restated from its recorded basis.
            data = schema.model_validate({"paragraphs": [
                {"issue_id": finding["issue_id"],
                 "text": " ".join([f"({item['id']})" for item in finding["basis_arguments"]]
                                  + [finding["recorded_reason"] or "No supported submission moved this issue during the hearing."])}
                for finding in payload["findings"]]})
        elif schema.__name__ == "IssueJudgement":
            # Deterministic demo assessment: a supported appellant argument shows a gap; the State never proves past the limits.
            issue, arguments = payload["issue"], payload["arguments"]
            appellant = bool(arguments) and arguments[0]["side"] == "appellant"
            limit = (issue["evidentiary_limits"] or [issue["question"]])[0]
            data = schema.model_validate({"answer": appellant, "argument_ids": [item["id"] for item in arguments],
                                          "reason": f"On the fixed record: {limit}" if appellant else "The record's limits remain."})
        elif schema.__name__ == "RegisterExtractionData":
            # Deterministic demo indexing: the first substantive sentence, filed under the issue sharing most words.
            words = lambda text: set(re.findall(r"[a-z]{4,}", text.casefold()))
            first = next((item for item in payload["sentences"] if len(item["text"]) >= 40), None)
            arguments = []
            if first:
                issue = max(payload["issues"], key=lambda item: len(words(item["question"]) & words(first["text"])))
                arguments.append({"sentences": [first["n"]], "issue_id": issue["id"], "responds_to": []})
            data = schema.model_validate({"arguments": arguments})
        elif schema is WitnessReplyData:
            passages = payload["retrieved_passages"]
            identification = next((item for item in passages if item["reference_id"] == "record.identification"), None)
            if identification:
                data = WitnessReplyData(answer="I saw a man of Ahmed's general build leaving the building, but the poor lighting prevented me from identifying his face.", answerable=True, record_refs=["record.identification"])
            else:
                data = WitnessReplyData(answer="The agreed record does not establish the requested fact.", answerable=False, record_refs=[passages[0]["reference_id"]])
        elif schema is ConsistencyCheckData:
            # Scripted mode is a deterministic demo, not a live consistency check - never flags.
            data = ConsistencyCheckData(contradicts=False, explanation="")
        else:
            actor = "state_counsel" if payload["prompt_version"] == "state_v1" else "judge"
            if actor == "state_counsel":
                text = "The State relies on the circumstances cumulatively, but accepts that motive and opportunity cannot replace a missing link in identification. Address why the recovery and CDR do not corroborate one another. [SC-NAVEED-2021]"
            elif payload["round"] == "closing_order":
                text = "The Court reserves its order. Counsel must identify whether the record proves every link beyond reasonable doubt and request only relief available on a conviction appeal. [SC-NAVEED-2021] [CRPC-423]"
            else:
                text = "Counsel, identify the precise record fact that completes—or fails to complete—the circumstantial chain. Confidence is not evidence, and the legal burden remains with the State. [SC-NAVEED-2021] [SC-RAJA-KHURRAM-2020]"
            allowed = [item["id"] for item in payload.get("allowed_authorities", [])]
            if allowed and any(marker not in allowed for marker in re.findall(r"\[([A-Z][A-Z0-9-]+)\]", text)):
                # A user-built case without the Ahmed authorities: the same bench, citing only what this case allows.
                text = re.sub(r"\s*\[[A-Z][A-Z0-9-]+\]", "", text).replace("the circumstantial chain", "the State's case") + f" [{allowed[0]}]"
            data = AgentReplyData(speaker=actor, text=text)
        return LLMResult(data=data, model="scripted-demo", digest="scripted-demo")


def _google_schema(value: Any) -> Any:
    if isinstance(value, list):
        return [_google_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    allowed = {
        "$defs", "$ref", "type", "format", "title", "description", "enum", "items",
        "minItems", "maxItems", "minLength", "maxLength", "minimum", "maximum", "anyOf",
        "oneOf", "properties", "additionalProperties", "required",
    }
    cleaned: dict[str, Any] = {}
    for key, item in value.items():
        if key not in allowed:
            continue
        if key in {"properties", "$defs"}:
            cleaned[key] = {name: _google_schema(schema) for name, schema in item.items()}
        else:
            cleaned[key] = _google_schema(item)
    if "const" in value:
        cleaned["enum"] = [value["const"]]
    return cleaned


class GoogleClient(LLMClient):
    mode = "live"
    provider = "google"

    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    @property
    def _headers(self) -> dict[str, str]:
        return {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}

    async def ready(self) -> tuple[bool, str | None, str]:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/models/{self.model}", headers=self._headers)
                response.raise_for_status()
            version = response.json().get("version", self.model)
            return True, f"google:{version}", "Google AI Studio model is ready"
        except (httpx.HTTPError, ValueError) as exc:
            return False, None, f"Google AI Studio is unavailable: {type(exc).__name__}: {exc}"

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": _google_schema(schema.model_json_schema()),
                "maxOutputTokens": payload["generation"]["num_predict"],
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    headers=self._headers,
                    json=body,
                )
                response.raise_for_status()
            result = response.json()
            text = result["candidates"][0]["content"]["parts"][0]["text"]
            version = response.headers.get("x-goog-model-version", self.model)
            return LLMResult(schema.model_validate_json(text), self.model, f"google:{version}")
        except (httpx.HTTPError, KeyError, IndexError, ValueError, ValidationError) as exc:
            raise LLMUnavailable(f"Google response failed validation: {type(exc).__name__}: {exc}") from exc
