"""Server-side case diary: one appeal argued over several hearings, remembered by the backend.

The frozen study endpoint (/session/respond) stays stateless; the diary stores every turn of every hearing, runs the
same judge / State-counsel pipeline over it, and lets a case adjourn and resume like a real appeal. Step 1 of
obsidian-vault/raw/Courtroom-Adjudication.md: later steps add the argument register, concessions, issue record and
a rule-based verdict on top of this store.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from .models import AgentReply, RoundId, SessionRequest, Side, Speaker, TranscriptTurn
from .monitoring import ExecutionMonitor

ROUNDS: list[RoundId] = ["opening", "grounds", "bench", "response_rebuttal", "closing_order"]
ROUND_LABELS = {"opening": "opening submissions", "grounds": "grounds of appeal", "bench": "questions from the bench",
                "response_rebuttal": "the State's response and rebuttal", "closing_order": "closing submissions"}
# SessionRequest caps a transcript at 60 turns; until the structured memory (argument register, bench notes) lands,
# the models see the most recent window of the whole case, across hearings.
MODEL_WINDOW = 60

Reply = Callable[[SessionRequest], Awaitable[AgentReply]]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DiaryTurn(BaseModel):
    speaker: Speaker
    kind: Literal["submission", "reply", "recap"]
    text: str
    round: RoundId
    hearing: int
    at: str
    citations: list[str] = []


class Hearing(BaseModel):
    number: int
    opened_at: str
    closed_at: str | None = None
    adjournment_note: str | None = None


class CaseDiary(BaseModel):
    diary_id: str
    case_id: Literal["ahmed_appeal"] = "ahmed_appeal"
    user_side: Side
    status: Literal["in_hearing", "adjourned", "arguments_closed"] = "in_hearing"
    round: RoundId = "opening"
    hearings: list[Hearing]
    turns: list[DiaryTurn] = []
    created_at: str
    updated_at: str


class DiarySummary(BaseModel):
    diary_id: str
    user_side: Side
    status: str
    round: RoundId
    hearing_count: int
    turn_count: int
    updated_at: str


class CreateDiaryRequest(BaseModel):
    user_side: Side = "appellant"


class SubmitTurnRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    advance: bool = True  # False keeps the exchange going within the current round

    @field_validator("text")
    @classmethod
    def no_blank_text(cls, value: str) -> str:
        if not value.strip(): raise ValueError("text cannot be blank")
        return value.strip()


class AdjournRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class DiaryUpdate(BaseModel):
    diary: CaseDiary
    new_turns: list[DiaryTurn]


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def _pending_direction(text: str) -> str | None:
    """The bench's last question, or failing that its direction to counsel ("Counsel, identify ...")."""
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.?!])\s+", text) if sentence.strip()]
    questions = [sentence for sentence in sentences if sentence.endswith("?")]
    if questions: return questions[-1]
    return next((sentence for sentence in sentences if sentence.startswith("Counsel,")), None)


def recap(diary: CaseDiary, previous: Hearing) -> str:
    """Deterministic recap from the stored record only (no model call, so nothing can be invented)."""
    last_submission = next((turn.text for turn in reversed(diary.turns) if turn.speaker == "student"), None)
    last_judge = next((turn.text for turn in reversed(diary.turns) if turn.speaker == "judge" and turn.kind == "reply"), None)
    opened = (previous.closed_at or previous.opened_at)[:10]
    parts = [f"Hearing {len(diary.hearings)}. When the Court last rose on {opened}, the appeal was at the stage of {ROUND_LABELS[diary.round]}."]
    if last_submission: parts.append(f"Learned counsel had submitted: “{_shorten(last_submission, 220)}”")
    pending = _pending_direction(last_judge) if last_judge else None
    if pending: parts.append(f"The Court's {'question' if pending.endswith('?') else 'direction'} remains pending: “{pending}”")
    if previous.adjournment_note: parts.append(f"The matter was adjourned {previous.adjournment_note.rstrip('.')}.")
    parts.append("Counsel may continue.")
    return " ".join(parts)


class DiaryStore:
    def __init__(self, directory: Path, reply: Reply, monitor: ExecutionMonitor) -> None:
        self.directory = directory; self.directory.mkdir(parents=True, exist_ok=True)
        self.reply = reply; self.monitor = monitor

    def _path(self, diary_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", diary_id): raise KeyError(diary_id)
        return self.directory / f"{diary_id}.json"

    def get(self, diary_id: str) -> CaseDiary:
        path = self._path(diary_id)
        if not path.is_file(): raise KeyError(diary_id)
        return CaseDiary.model_validate_json(path.read_text(encoding="utf-8"))

    def _save(self, diary: CaseDiary) -> None:
        diary.updated_at = _now(); path = self._path(diary.diary_id); temporary = path.with_suffix(".tmp")
        temporary.write_text(diary.model_dump_json(indent=1), encoding="utf-8"); os.replace(temporary, path)  # atomic

    def list(self) -> list[DiarySummary]:
        diaries = []
        for path in sorted(self.directory.glob("*.json")):
            try: diary = CaseDiary.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError: continue
            diaries.append(DiarySummary(diary_id=diary.diary_id, user_side=diary.user_side, status=diary.status, round=diary.round,
                                        hearing_count=len(diary.hearings), turn_count=len(diary.turns), updated_at=diary.updated_at))
        return sorted(diaries, key=lambda item: item.updated_at, reverse=True)

    def create(self, user_side: Side) -> CaseDiary:
        now = _now()
        diary = CaseDiary(diary_id=uuid4().hex, user_side=user_side, hearings=[Hearing(number=1, opened_at=now)], created_at=now, updated_at=now)
        self._save(diary); self.monitor.record("diary.created", diary_id=diary.diary_id, user_side=user_side)
        return diary

    def _turn(self, diary: CaseDiary, speaker: Speaker, kind: str, text: str, citations: list[str] | None = None) -> DiaryTurn:
        return DiaryTurn(speaker=speaker, kind=kind, text=text, round=diary.round, hearing=diary.hearings[-1].number, at=_now(), citations=citations or [])

    async def _ask(self, diary: CaseDiary, prompt_version: str) -> DiaryTurn:
        window = [TranscriptTurn(speaker=turn.speaker, text=turn.text) for turn in diary.turns[-MODEL_WINDOW:]]
        reply = await self.reply(SessionRequest(case_id=diary.case_id, user_side=diary.user_side, round=diary.round, transcript=window, prompt_version=prompt_version))
        return self._turn(diary, reply.speaker, "reply", reply.text, [citation.id for citation in reply.citations])

    async def submit(self, diary_id: str, request: SubmitTurnRequest) -> DiaryUpdate:
        diary = self.get(diary_id)
        if diary.status == "adjourned": raise ValueError("the case is adjourned; resume it before submitting")
        if diary.status == "arguments_closed": raise ValueError("arguments are closed in this case")
        start = len(diary.turns)  # work on the loaded copy; nothing is saved unless every model call succeeds
        diary.turns.append(self._turn(diary, "student", "submission", request.text))
        diary.turns.append(await self._ask(diary, "judge_v1"))
        if request.advance:
            if diary.round == ROUNDS[-1]: diary.status = "arguments_closed"
            else:
                diary.round = ROUNDS[ROUNDS.index(diary.round) + 1]
                # Mirrors the clients: State counsel opens the response round only when the user appears for the appellant.
                if diary.round == "response_rebuttal" and diary.user_side == "appellant": diary.turns.append(await self._ask(diary, "state_v1"))
        self._save(diary)
        self.monitor.record("diary.turn", diary_id=diary_id, round=diary.round, status=diary.status, new_turns=len(diary.turns) - start, total_turns=len(diary.turns))
        return DiaryUpdate(diary=diary, new_turns=diary.turns[start:])

    def adjourn(self, diary_id: str, note: str | None) -> CaseDiary:
        diary = self.get(diary_id)
        if diary.status != "in_hearing": raise ValueError("only a case in hearing can be adjourned")
        diary.hearings[-1].closed_at = _now(); diary.hearings[-1].adjournment_note = note; diary.status = "adjourned"
        self._save(diary); self.monitor.record("diary.adjourned", diary_id=diary_id, hearing=diary.hearings[-1].number)
        return diary

    def resume(self, diary_id: str) -> DiaryUpdate:
        diary = self.get(diary_id)
        if diary.status != "adjourned": raise ValueError("only an adjourned case can be resumed")
        previous = diary.hearings[-1]
        diary.hearings.append(Hearing(number=previous.number + 1, opened_at=_now())); diary.status = "in_hearing"
        start = len(diary.turns); diary.turns.append(self._turn(diary, "judge", "recap", recap(diary, previous)))
        self._save(diary); self.monitor.record("diary.resumed", diary_id=diary_id, hearing=diary.hearings[-1].number)
        return DiaryUpdate(diary=diary, new_turns=diary.turns[start:])


def create_diary_router(store: DiaryStore) -> APIRouter:
    router = APIRouter(prefix="/diaries", tags=["case diary"])

    def load(call):
        try: return call()
        except KeyError: raise HTTPException(404, "Case diary not found")
        except ValueError as exc: raise HTTPException(409, str(exc))

    @router.post("", response_model=CaseDiary)
    async def create(body: CreateDiaryRequest) -> CaseDiary: return store.create(body.user_side)

    @router.get("", response_model=list[DiarySummary])
    async def list_diaries() -> list[DiarySummary]: return store.list()

    @router.get("/{diary_id}", response_model=CaseDiary)
    async def get(diary_id: str) -> CaseDiary: return load(lambda: store.get(diary_id))

    @router.post("/{diary_id}/turns", response_model=DiaryUpdate)
    async def submit(diary_id: str, body: SubmitTurnRequest) -> DiaryUpdate:
        try: return await store.submit(diary_id, body)
        except KeyError: raise HTTPException(404, "Case diary not found")
        except ValueError as exc: raise HTTPException(409, str(exc))

    @router.post("/{diary_id}/adjourn", response_model=CaseDiary)
    async def adjourn(diary_id: str, body: AdjournRequest) -> CaseDiary: return load(lambda: store.adjourn(diary_id, body.note))

    @router.post("/{diary_id}/resume", response_model=DiaryUpdate)
    async def resume(diary_id: str) -> DiaryUpdate: return load(lambda: store.resume(diary_id))

    return router
