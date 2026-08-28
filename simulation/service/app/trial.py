from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from .models import ActionOption, EvidenceItem, Objective, PlayerAction, TrialEvent, TrialState


OBJECTIONS = ["LEADING", "HEARSAY", "IRRELEVANT", "SPECULATION", "ARGUMENTATIVE"]


class TrialStore:
    """Backend-owned local persistence for the single-player educational trial."""
    def __init__(self, runtime_dir: Path) -> None:
        self.path = runtime_dir / "trial_sessions.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.sessions = self._load()

    def create(self) -> TrialState:
        state = TrialState(session_id=str(uuid4()), case_id="ahmed_appeal", stage="preparation", current_turn="player", available_actions=[], objectives=self._objectives(), evidence=self._evidence(), witness_state="waiting", score=0, events=[])
        self._refresh(state); self.sessions[state.session_id] = state; self._save(); return state

    def get(self, session_id: str) -> TrialState:
        if session_id not in self.sessions: raise KeyError(session_id)
        return self.sessions[session_id]

    def act(self, session_id: str, action: PlayerAction) -> TrialState:
        state = self.get(session_id)
        if action.type not in {item.type for item in state.available_actions}: raise ValueError("action is not available in the current backend state")
        if action.type in {"ASK_QUESTION", "SUBMIT_CLOSING"} and not action.text:
            raise ValueError("this action requires a response")
        if action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"} and not action.evidence_id:
            raise ValueError("this action requires an evidence item")
        state.feedback = None
        if action.type == "CALL_WITNESS":
            state.stage = "examination"; state.witness_state = "under_examination"; state.events = [TrialEvent(type="WitnessCalled", speaker_id="judge_01", text="Call Sana Tariq to the witness stand."), TrialEvent(type="WitnessSpeak", speaker_id="witness_01", text="My Lord, I saw a man of Ahmed's general build leaving the building, but poor lighting prevented me from identifying his face.")]
        elif action.type == "ASK_QUESTION":
            question = (action.text or "").lower(); concession = "lighting" in question or "identify" in question or "face" in question
            answer = "I could not identify the person's face because the lighting was poor." if concession else "I can only repeat what I observed: a person of general build leaving the building."
            state.events = [TrialEvent(type="StudentSpeak", speaker_id="defence_01", text=action.text), TrialEvent(type="WitnessSpeak", speaker_id="witness_01", text=answer)]; state.score += 2 if concession else 0
            state.feedback = TrialEvent(type="Feedback", text="The answer is limited to the fixed record; the initial section 161 account did not identify a face.", metadata={"score_delta": "2" if concession else "0", "category": "Questioning"})
        elif action.type == "OBJECT":
            if action.subtype not in OBJECTIONS: raise ValueError("objection subtype is not recognised")
            sustained = action.subtype == "SPECULATION"
            state.events = [TrialEvent(type="JudgeRuling", speaker_id="judge_01", text="Objection sustained." if sustained else "Objection overruled.")]; state.score += 2 if sustained else -1
            state.feedback = TrialEvent(type="Feedback", text="The Court applied the selected objection to the current fixed examination state.", metadata={"score_delta": "2" if sustained else "-1", "category": "Procedure"})
        elif action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"}:
            item = next((e for e in state.evidence if e.id == action.evidence_id), None)
            if item is None: raise ValueError("evidence does not belong to this case")
            if action.type == "PRESENT_EVIDENCE": item.presented = True; state.events = [TrialEvent(type="EvidencePresented", speaker_id="defence_01", text=f"Defence presents {item.title}.", metadata={"evidence_id": item.id})]
            else: item.inspected = True; state.events = [TrialEvent(type="EvidenceExamined", text=item.summary, metadata={"evidence_id": item.id, **item.metadata})]
        elif action.type == "END_EXAMINATION":
            state.stage = "closing"; state.witness_state = "finished"; state.events = [TrialEvent(type="JudgeSpeak", speaker_id="judge_01", text="The witness may step down. Counsel may make a closing submission.")]
        else:
            state.stage = "complete"; state.current_turn = "court"; state.score += 5; state.events = [TrialEvent(type="StudentSpeak", speaker_id="defence_01", text=action.text), TrialEvent(type="Verdict", speaker_id="judge_01", text="The Court reserves its educational verdict on the fixed record."), TrialEvent(type="Feedback", text="Performance feedback is based on the backend action record.", metadata={"score_delta": "5", "category": "Argumentation"})]
        self._refresh(state); self._save(); return state

    def _refresh(self, state: TrialState) -> None:
        if state.stage == "preparation": state.available_actions = [ActionOption(type="EXAMINE_EVIDENCE", label="Inspect evidence"), ActionOption(type="PRESENT_EVIDENCE", label="Present evidence"), ActionOption(type="CALL_WITNESS", label="Call witness")]
        elif state.stage == "examination": state.available_actions = [ActionOption(type="ASK_QUESTION", label="Ask witness question"), ActionOption(type="OBJECT", label="Object", subtypes=OBJECTIONS), ActionOption(type="EXAMINE_EVIDENCE", label="Inspect evidence"), ActionOption(type="END_EXAMINATION", label="End examination")]
        elif state.stage == "closing": state.available_actions = [ActionOption(type="SUBMIT_CLOSING", label="Submit closing")]
        else: state.available_actions = []
        for objective in state.objectives:
            objective.complete = (objective.id == "review" and any(e.inspected for e in state.evidence)) or (objective.id == "witness" and state.witness_state != "waiting") or (objective.id == "closing" and state.stage == "complete")

    @staticmethod
    def _objectives() -> list[Objective]: return [Objective(id="review", text="Review an item of evidence", complete=False), Objective(id="witness", text="Examine Sana Tariq", complete=False), Objective(id="closing", text="Deliver a closing submission", complete=False)]
    @staticmethod
    def _evidence() -> list[EvidenceItem]: return [EvidenceItem(id="cdr", title="Mobile CDR summary", kind="document", summary="Ahmed's phone connected to a broad-area tower between 7:58 p.m. and 8:42 p.m.; it does not place him inside Bilal's office.", metadata={"source": "Agreed record", "type": "Document"}), EvidenceItem(id="cctv", title="CCTV still description", kind="image", summary="A dark sedan entered at 8:06 p.m. and left at 8:39 p.m.; neither registration nor driver is visible.", metadata={"source": "Agreed record", "type": "Image"}), EvidenceItem(id="recovery", title="Knife recovery report", kind="document", summary="The knife was recovered from a shared storeroom; human blood was not identified as the deceased's and no usable fingerprints were recovered.", metadata={"source": "Agreed record", "type": "Document"})]
    def _save(self) -> None:
        self.path.write_text(json.dumps({key: value.model_dump() for key, value in self.sessions.items()}), encoding="utf-8")

    def _load(self) -> dict[str, TrialState]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return {key: TrialState.model_validate(value) for key, value in data.items()}
        except (OSError, ValueError, TypeError):
            return {}


def create_trial_router(store: TrialStore) -> APIRouter:
    router = APIRouter(prefix="/sessions", tags=["trial"])
    @router.post("", response_model=TrialState, status_code=201)
    async def create_session() -> TrialState: return store.create()
    @router.get("/{session_id}", response_model=TrialState)
    async def get_session(session_id: str) -> TrialState:
        try: return store.get(session_id)
        except KeyError as exc: raise HTTPException(404, "Trial session not found") from exc
    @router.post("/{session_id}/actions", response_model=TrialState)
    async def submit_action(session_id: str, action: PlayerAction) -> TrialState:
        try: return store.act(session_id, action)
        except KeyError as exc: raise HTTPException(404, "Trial session not found") from exc
        except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    return router
