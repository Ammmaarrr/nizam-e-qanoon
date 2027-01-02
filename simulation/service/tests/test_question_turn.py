"""A question in the player's own words, answered without needless waiting and in the right words (D-454)."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.llm import LLMResult
from service.app.main import create_app
from service.app.models import ChiefObjectionData, ConsistencyCheckData, ObjectionRulingData, StateObjectionData, WitnessReplyData
from service.app.trial import INCONSISTENT, addressed

from .test_trial_api import _CrossDouble, _ScriptableConsistencyClient, _to_cross


@pytest.mark.parametrize("said, role, right", [
    ("I did not see his face, sir.", "defence", "I did not see his face, madam."),
    ("Sir, I do not know.", "defence", "Madam, I do not know."),
    ("No, madam.", "prosecution", "No, sir."),
    ("No, sir.", "judge", "No, my Lord."),
    ("He sat beside the desert.", "defence", "He sat beside the desert."),
])
def test_the_witness_addresses_whoever_is_asking(said, role, right):
    assert addressed(said, role) == right


class _Room(_ScriptableConsistencyClient):
    """Opposing counsel and the witness each wait until the other has been asked: a turn that asks them one after another hangs."""

    def __init__(self, objects: bool = False) -> None:
        super().__init__("I know nothing about his phone, sir.", ConsistencyCheckData(contradicts=True, explanation="Two things she said."))
        self.objects, self.screened, self.asked = objects, asyncio.Event(), asyncio.Event()

    async def generate(self, system, payload, schema):
        if schema in (StateObjectionData, ChiefObjectionData):
            self.screened.set()
            await asyncio.wait_for(self.asked.wait(), 5)
            data = schema(objects=True, ground="ARGUMENTATIVE", line="Objection, my Lord. Counsel is badgering the witness.") if self.objects else schema(objects=False, ground="NONE", line="")
            return LLMResult(data=data, model="room", digest="room")
        if schema is ObjectionRulingData:
            return LLMResult(data=schema(sustained=True, ruling="Sustained. Put it properly.", reason="It argues with the witness under [QSO-148].", authority_ids=["QSO-148"]), model="room", digest="room")
        if schema is WitnessReplyData:
            self.asked.set()
            await asyncio.wait_for(self.screened.wait(), 5)
        return await super().generate(system, payload, schema)


def _hearing(tmp_path, room, difficulty="medium"):
    double = _CrossDouble(room)
    client = TestClient(create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path), double))
    return client, double


def test_counsel_and_the_witness_are_asked_at_once_and_the_remark_is_the_fixed_line(tmp_path):
    client, double = _hearing(tmp_path, _Room())
    with client:
        session_id = client.post("/sessions", json={"difficulty": "medium"}).json()["session_id"]
        _to_cross(client, session_id, double)
        answer = client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "What did the CDR show about his phone?"})
    assert answer.status_code == 200
    events = {event["type"]: event for event in answer.json()["events"]}
    assert events["WitnessSpeak"]["text"] == "I know nothing about his phone, madam."
    assert events["WitnessFlagged"]["text"] == INCONSISTENT
    assert answer.json()["witness_flag_reason"] == "Two things she said."


def test_an_answer_to_a_disallowed_question_leaves_no_trace(tmp_path):
    client, double = _hearing(tmp_path, _Room(objects=True))
    with client:
        session_id = client.post("/sessions", json={"difficulty": "medium"}).json()["session_id"]
        _to_cross(client, session_id, double)
        before = client.get(f"/sessions/{session_id}").json()["witness_answer_log"]
        answer = client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "What did the CDR show about his phone?"})
    assert answer.status_code == 200
    body = answer.json()
    assert [event["type"] for event in body["events"]] == ["StudentSpeak", "Objection", "JudgeRuling"]
    assert body["witness_answer_log"] == before
    assert "I know nothing about his phone" not in answer.text
