"""Providers with no model behind them (docs/05 §13 G0: "no external model required in CI").

ScriptedProvider: returns the replies it was given, in order, and records every request it saw.
ReplayProvider: returns the completion stored for a prompt's exact bytes (INV-3 replay means returning the stored
response, never regenerating it, docs/05 §1.1); a prompt it has not seen is PROVIDER_UNAVAILABLE.
"""
from __future__ import annotations

import hashlib
import json

from nizam.generation.contracts import ProviderCompletion, ProviderFailure, ProviderRequest


def request_key(req: ProviderRequest) -> str:
    return hashlib.sha256(json.dumps(dict(messages=list(req.messages), schema=req.json_schema), sort_keys=True,
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


class ScriptedProvider:
    def __init__(self, *replies, model: str = "scripted"):
        self._replies = list(replies)
        self.model = model
        self.seen: list[ProviderRequest] = []

    def complete(self, req: ProviderRequest) -> ProviderCompletion | ProviderFailure:
        self.seen.append(req)
        if not self._replies:
            return ProviderFailure("PROVIDER_UNAVAILABLE", "no scripted reply left")
        r = self._replies.pop(0)
        if isinstance(r, (ProviderCompletion, ProviderFailure)):
            return r
        return ProviderCompletion(text=r if isinstance(r, str) else json.dumps(r), finish="stop", model=self.model)

    def capabilities(self) -> dict:
        return dict(schema="json_schema_2020_12", snapshot=self.model, retention="none", region="local",
                    max_context=None)


class ReplayProvider:
    def __init__(self, recorded: dict[str, ProviderCompletion]):
        self._recorded = dict(recorded)

    def complete(self, req: ProviderRequest) -> ProviderCompletion | ProviderFailure:
        hit = self._recorded.get(request_key(req))
        return hit if hit is not None else ProviderFailure("PROVIDER_UNAVAILABLE", "no recorded completion")

    def capabilities(self) -> dict:
        return dict(schema="json_schema_2020_12", snapshot="replay", retention="stored", region="local",
                    max_context=None)
