from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


RoundId = Literal["opening", "grounds", "bench", "response_rebuttal", "closing_order"]
Side = Literal["appellant", "state"]
Speaker = Literal["student", "judge", "state_counsel"]
StateArgumentId = Literal["motive_and_timing", "identification_weight", "cumulative_subject_to_links"]


class TranscriptTurn(BaseModel):
    speaker: Speaker
    text: str = Field(min_length=1, max_length=4000)

    @field_validator("text")
    @classmethod
    def no_blank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text cannot be blank")
        return value


class SessionRequest(BaseModel):
    case_id: Literal["ahmed_appeal"]
    user_side: Side
    round: RoundId
    transcript: list[TranscriptTurn] = Field(max_length=60)
    prompt_version: Literal["judge_v0", "judge_v1", "state_v1"]

    @field_validator("prompt_version")
    @classmethod
    def side_and_prompt_are_coherent(cls, value: str) -> str:
        return value


class Citation(BaseModel):
    id: str
    title: str
    citation: str
    source_url: str


class AgentReplyData(BaseModel):
    speaker: Literal["judge", "state_counsel"]
    text: str = Field(
        min_length=1,
        max_length=6000,
        description="An original courtroom response that follows mandatory_action; never copy the student submission.",
    )


class StateReplyData(BaseModel):
    speaker: Literal["state_counsel"]
    argument_id: StateArgumentId = Field(
        description="Select exactly one ID from allowed_state_arguments; the server renders its packet-authored text.",
    )


class AgentReply(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    speaker: Literal["judge", "state_counsel"]
    text: str
    citations: list[Citation]
    prompt_version: str
    packet_version: str
    model: str
    model_digest: str
    provider: Literal["ollama", "google", "scripted"]
    mode: Literal["live", "scripted"]
    banner: str | None = None


class ScoreItem(BaseModel):
    transcript_quote: str = Field(min_length=1, max_length=1000)
    issue: str = Field(min_length=1, max_length=500)
    explanation: str = Field(min_length=1, max_length=2000)
    reference_id: str
    improvement: str = Field(min_length=1, max_length=1200)


class ScorecardData(BaseModel):
    items: list[ScoreItem] = Field(min_length=1, max_length=6)


class Scorecard(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    items: list[ScoreItem]
    prompt_version: str
    packet_version: str
    model: str
    model_digest: str
    provider: Literal["ollama", "google", "scripted"]
    mode: Literal["live", "scripted"]
    banner: str | None = None


class Readiness(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    ready: bool
    mode: str
    model: str
    model_digest: str | None = None
    provider: Literal["ollama", "google", "scripted"]
    detail: str
