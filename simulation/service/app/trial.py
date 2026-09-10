from __future__ import annotations

import json
import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from .case_rag import CaseRag
from .llm import LLMClient, LLMUnavailable
from .models import ActionOption, EvidenceItem, Objective, PerformanceMetric, PlayerAction, TrialEvent, TrialState, WitnessReplyData
from .monitoring import ExecutionMonitor
from .packet import CasePacket, PacketError


OBJECTIONS = ["LEADING", "HEARSAY", "IRRELEVANT", "SPECULATION", "ARGUMENTATIVE"]
MAX_STORED_SESSIONS = 12


class WitnessResponseUnavailable(RuntimeError):
    pass


class TrialStore:
    """Backend-owned local persistence for the single-player educational trial."""
    def __init__(self, runtime_dir: Path, packet: CasePacket, llm: LLMClient, monitor: ExecutionMonitor) -> None:
        self.path = runtime_dir / "trial_sessions.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.packet = packet
        self.rag = CaseRag(packet)
        self.llm = llm
        self.monitor = monitor
        self.sessions = self._load()

    def create(self) -> TrialState:
        state = TrialState(session_id=str(uuid4()), case_id="ahmed_appeal", stage="preparation", current_turn="player", available_actions=[], objectives=self._objectives(), evidence=self._evidence(), witness_state="waiting", score=0, performance=self._performance(), events=[])
        self._refresh(state); self.sessions[state.session_id] = state; self._prune(); self._save(); return state

    def get(self, session_id: str) -> TrialState:
        if session_id not in self.sessions: raise KeyError(session_id)
        return self.sessions[session_id]

    async def act(self, session_id: str, action: PlayerAction) -> TrialState:
        state = self.get(session_id)
        if action.type not in {item.type for item in state.available_actions}: raise ValueError("action is not available in the current backend state")
        if action.type in {"ASK_QUESTION", "SUBMIT_CLOSING"} and not action.text:
            raise ValueError("this action requires a response")
        if action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"} and not action.evidence_id:
            raise ValueError("this action requires an evidence item")
        if action.type == "CALL_WITNESS":
            state.feedback = None
            state.stage = "examination"; state.witness_state = "under_examination"; state.events = [TrialEvent(type="WitnessCalled", speaker_id="judge_01", text="Call Sana Tariq to the witness stand."), TrialEvent(type="WitnessSpeak", speaker_id="witness_01", text="My Lord, I saw a man of Ahmed's general build leaving the building, but poor lighting prevented me from identifying his face.")]
        elif action.type == "ASK_QUESTION":
            reply, references = await self._witness_reply(state, action.text or "")
            state.feedback = None
            eligible = reply.answerable and "record.identification" in reply.record_refs
            delta = self._score_once(state, "question:record.identification", "Questioning", 2) if eligible else 0
            state.events = [TrialEvent(type="StudentSpeak", speaker_id="defence_01", text=action.text), TrialEvent(type="WitnessSpeak", speaker_id="witness_01", text=reply.answer, metadata={"record_refs": ",".join(reply.record_refs), "answerable": str(reply.answerable).lower()})]
            state.feedback = TrialEvent(type="Feedback", text="The witness answer was generated only from the retrieved case record.", metadata={"score_delta": str(delta), "category": "Questioning", "record_refs": ",".join(reply.record_refs)})
            if delta == 0: state.feedback.text += " No new questioning credit was earned; each credited topic scores once."
        elif action.type == "OBJECTION":
            state.feedback = None
            if action.subtype not in OBJECTIONS: raise ValueError("objection subtype is not recognised")
            sustained = action.subtype == "SPECULATION"
            delta = self._score_once(state, "objection:" + action.subtype, "Procedure", 2 if sustained else -1)
            state.events = [TrialEvent(type="Objection", speaker_id="defence_01", text=f"Objection, {action.subtype.lower()}!"), TrialEvent(type="JudgeRuling", speaker_id="judge_01", text="Objection sustained." if sustained else "Objection overruled.")]
            state.feedback = TrialEvent(type="Feedback", text=("Objection sustained. The selected objection applies to the current fixed examination state. Tip: keep challenging testimony that goes beyond the witness's recorded basis." if sustained else "Objection overruled. The selected objection did not apply to the current fixed examination state. Tip: match the objection subtype to the specific question or answer."), metadata={"score_delta": str(delta), "category": "Procedure"})
            if delta == 0: state.feedback.text += " This subtype was already scored in this fixed exercise; retrying does not change your score."
        elif action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"}:
            state.feedback = None
            item = next((e for e in state.evidence if e.id == action.evidence_id), None)
            if item is None: raise ValueError("evidence does not belong to this case")
            if action.type == "PRESENT_EVIDENCE":
                delta = 0 if item.presented else 1
                item.presented = True; self._add_score(state, "Evidence Handling", delta)
                state.events = [TrialEvent(type="EvidencePresented", speaker_id="defence_01", text=f"Defence presents {item.title}.", metadata={"evidence_id": item.id})]
                state.feedback = TrialEvent(type="Feedback", text="The exhibit is now before the educational court." if delta else "This exhibit was already presented. Presenting it again adds no action points.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
            else:
                delta = 0 if item.inspected else 1
                item.inspected = True; self._add_score(state, "Evidence Handling", delta)
                state.events = [TrialEvent(type="EvidenceExamined", text=item.summary, metadata={"evidence_id": item.id, **item.metadata})]
                state.feedback = TrialEvent(type="Feedback", text="The exhibit details are limited to the fixed record." if delta else "Review the exhibit as often as needed. Its inspection point has already been awarded.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
        elif action.type == "END_EXAMINATION":
            state.feedback = None
            state.stage = "closing"; state.witness_state = "finished"; state.events = [TrialEvent(type="WitnessReturned", speaker_id="witness_01", text="The witness returns to the waiting area."), TrialEvent(type="JudgeSpeak", speaker_id="judge_01", text="The witness may step down. Counsel may make a closing submission.")]
        else:
            state.feedback = None
            state.stage = "complete"; state.current_turn = "court"; self._add_score(state, "Argumentation", 5)
            state.events = [TrialEvent(type="StudentSpeak", speaker_id="defence_01", text=action.text), TrialEvent(type="Verdict", speaker_id="judge_01", text="The Court reserves its educational verdict on the fixed record."), TrialEvent(type="Feedback", text="Performance feedback is based on the backend action record.", metadata={"score_delta": "5", "category": "Argumentation"})]
            state.feedback = TrialEvent(type="Feedback", text="Performance feedback is based on the backend action record.", metadata={"score_delta": "5", "category": "Argumentation"})
        self._refresh(state); self._save(); return state

    async def _witness_reply(self, state: TrialState, question: str) -> tuple[WitnessReplyData, set[str]]:
        passages, relevant = self.rag.retrieve(state.case_id, question)
        references = {passage.reference_id for passage in passages}
        payload = {"case_id": state.case_id, "question": question, "retrieved_passages": [{"reference_id": passage.reference_id, "section": passage.section, "text": passage.text} for passage in passages], "retrieval_relevant": relevant, "generation": {"temperature": 0, "num_predict": 220}}
        self.monitor.record("trial.witness.retrieval.completed", session_id=state.session_id, case_id=state.case_id, question=question, relevant=relevant, record_refs=sorted(references), passage_count=len(passages))
        system = "You are Sana Tariq, a witness in a fictional educational courtroom. Answer only from retrieved_passages. Do not make legal conclusions, decide guilt, or name facts outside those passages. Return concise neutral testimony and cite only record_refs supplied in retrieved_passages. When retrieval_relevant is false, answer exactly that the agreed record does not establish the requested fact and set answerable false."
        try:
            result = await self.llm.generate(system, payload, WitnessReplyData)
            reply = WitnessReplyData.model_validate(result.data)
            self._validate_witness_reply(reply, references, relevant)
        except (LLMUnavailable, PacketError, ValueError, TypeError) as exc:
            self.monitor.record("trial.witness.generation.failed", session_id=state.session_id, case_id=state.case_id, error=f"{type(exc).__name__}: {exc}")
            raise WitnessResponseUnavailable("Witness response is unavailable. Your question is still saved in the draft; please retry.") from exc
        self.monitor.record("trial.witness.generation.validated", session_id=state.session_id, case_id=state.case_id, model=result.model, model_digest=result.digest, answerable=reply.answerable, record_refs=reply.record_refs, answer_characters=len(reply.answer))
        return reply, references

    @staticmethod
    def _validate_witness_reply(reply: WitnessReplyData, references: set[str], relevant: bool) -> None:
        if not set(reply.record_refs).issubset(references): raise PacketError("witness cited a record reference that was not retrieved")
        # ponytail: count sentence-final punctuation (a terminator that ends the string or precedes whitespace + a
        # capital/quote/digit), not every dot, so a faithful answer citing record clock times like "7:58 p.m." is not
        # mis-flagged. May over-count before a capitalised abbreviation ("Mr. Khan"); swap for a real sentence splitter if witness answers ever get longer.
        if len(re.findall(r"[.!?]+(?=\s+[\"'(\[]?[A-Z0-9]|\s*$)", reply.answer)) > 3: raise PacketError("witness answer is not concise")
        if re.search(r"\b(guilty|convict(?:ion|ed)?|acquit|liable|legal conclusion)\b", reply.answer, re.I): raise PacketError("witness answer contains a legal conclusion")
        if not relevant and (reply.answerable or reply.answer.casefold() != "the agreed record does not establish the requested fact."): raise PacketError("unsupported question was not identified as unsupported")

    def _refresh(self, state: TrialState) -> None:
        if state.stage == "preparation": state.available_actions = [ActionOption(type="EXAMINE_EVIDENCE", label="Inspect evidence"), ActionOption(type="PRESENT_EVIDENCE", label="Present evidence"), ActionOption(type="CALL_WITNESS", label="Call witness")]
        elif state.stage == "examination": state.available_actions = [ActionOption(type="ASK_QUESTION", label="Ask witness question"), ActionOption(type="OBJECTION", label="Objection", subtypes=OBJECTIONS), ActionOption(type="EXAMINE_EVIDENCE", label="Inspect evidence"), ActionOption(type="END_EXAMINATION", label="End examination")]
        elif state.stage == "closing": state.available_actions = [ActionOption(type="SUBMIT_CLOSING", label="Submit closing")]
        else: state.available_actions = []
        for objective in state.objectives:
            objective.complete = (objective.id == "review" and any(e.inspected for e in state.evidence)) or (objective.id == "present" and any(e.presented for e in state.evidence)) or (objective.id == "witness" and state.witness_state != "waiting") or (objective.id == "closing" and state.stage == "complete")

    @staticmethod
    def _objectives() -> list[Objective]: return [Objective(id="review", text="Review an item of evidence", complete=False), Objective(id="present", text="Present an exhibit", complete=False), Objective(id="witness", text="Examine Sana Tariq", complete=False), Objective(id="closing", text="Deliver a closing submission", complete=False)]
    @staticmethod
    def _performance() -> list[PerformanceMetric]: return [PerformanceMetric(category=category, score=0) for category in ("Questioning", "Evidence Handling", "Procedure", "Argumentation")]
    @staticmethod
    def _evidence() -> list[EvidenceItem]:
        return [EvidenceItem(id="cdr", title="Mobile CDR summary", kind="document", summary="Ahmed's phone connected to a broad-area tower between 7:58 p.m. and 8:42 p.m.; it does not place him inside Bilal's office.", metadata={"source": "Agreed record", "type": "Document"}, metadata_text="Source: Agreed record | Type: Document"), EvidenceItem(id="cctv", title="CCTV still description", kind="image", summary="A dark sedan entered at 8:06 p.m. and left at 8:39 p.m.; neither registration nor driver is visible.", metadata={"source": "Agreed record", "type": "Image"}, metadata_text="Source: Agreed record | Type: Image"), EvidenceItem(id="recovery", title="Knife recovery report", kind="document", summary="The knife was recovered from a shared storeroom; human blood was not identified as the deceased's and no usable fingerprints were recovered.", metadata={"source": "Agreed record", "type": "Document"}, metadata_text="Source: Agreed record | Type: Document")]
    def _save(self) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({key: value.model_dump() for key, value in self.sessions.items()}), encoding="utf-8")
        temporary.replace(self.path)

    def _prune(self) -> None:
        # ponytail: retain a small recent-recovery window; replace with per-user expiry when sessions become multi-user.
        while len(self.sessions) > MAX_STORED_SESSIONS:
            del self.sessions[next(iter(self.sessions))]

    def _load(self) -> dict[str, TrialState]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            sessions: dict[str, TrialState] = {}
            for key, value in data.items():
                try:
                    if "performance" not in value:
                        value["performance"] = [item.model_dump() for item in self._performance()]
                    sessions[key] = TrialState.model_validate(value)
                except (ValueError, TypeError):
                    continue
            return sessions
        except (OSError, ValueError, TypeError):
            return {}

    def _score_once(self, state: TrialState, key: str, category: str, delta: int) -> int:
        # ponytail: one credited topic and five objection subtypes in this fixed exercise.
        # Expand keys alongside authored scoring opportunities when adding cases.
        if key in state.scored_actions:
            return 0
        state.scored_actions.append(key)
        self._add_score(state, category, delta)
        return delta

    @staticmethod
    def _add_score(state: TrialState, category: str, delta: int) -> None:
        state.score += delta
        metric = next(item for item in state.performance if item.category == category)
        metric.score += delta


def create_trial_router(store: TrialStore, monitor: ExecutionMonitor) -> APIRouter:
    router = APIRouter(prefix="/sessions", tags=["trial"])
    @router.post("", response_model=TrialState, status_code=201)
    async def create_session() -> TrialState:
        monitor.record("trial.session.create.started")
        state = store.create()
        monitor.record("trial.session.created", session_id=state.session_id, stage=state.stage, score=state.score, actions=[item.type for item in state.available_actions], persisted_path=str(store.path))
        return state
    @router.get("/{session_id}", response_model=TrialState)
    async def get_session(session_id: str) -> TrialState:
        try:
            state = store.get(session_id)
        except KeyError as exc:
            monitor.record("trial.session.read.rejected", session_id=session_id, reason="session_not_found")
            raise HTTPException(404, "Trial session not found") from exc
        monitor.record("trial.session.read", session_id=session_id, stage=state.stage, score=state.score, available_actions=[item.type for item in state.available_actions])
        return state
    @router.post("/{session_id}/actions", response_model=TrialState)
    async def submit_action(session_id: str, action: PlayerAction) -> TrialState:
        monitor.record("trial.action.received", session_id=session_id, action=action.type, subtype=action.subtype, evidence_id=action.evidence_id, text_length=len(action.text or ""))
        try:
            before = store.get(session_id)
            stage_before, score_before = before.stage, before.score
            monitor.record("trial.action.validated", session_id=session_id, action=action.type, stage=stage_before, available_actions=[item.type for item in before.available_actions])
            state = await store.act(session_id, action)
        except KeyError as exc:
            monitor.record("trial.action.rejected", session_id=session_id, action=action.type, reason="session_not_found")
            raise HTTPException(404, "Trial session not found") from exc
        except ValueError as exc:
            monitor.record("trial.action.rejected", session_id=session_id, action=action.type, reason=str(exc))
            raise HTTPException(422, str(exc)) from exc
        except WitnessResponseUnavailable as exc:
            monitor.record("trial.action.retry_required", session_id=session_id, action=action.type, reason=str(exc))
            raise HTTPException(503, str(exc)) from exc
        monitor.record(
            "trial.action.completed", session_id=session_id, action=action.type, subtype=action.subtype,
            evidence_id=action.evidence_id, text_length=len(action.text or ""), stage_before=stage_before,
            stage_after=state.stage, score_before=score_before, score_after=state.score,
            events=[event.type for event in state.events], feedback=state.feedback.type if state.feedback else None,
        )
        monitor.record("trial.persistence.completed", session_id=session_id, path=str(store.path), stored_bytes=store.path.stat().st_size)
        return state
    return router
