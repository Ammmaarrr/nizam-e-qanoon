import json
from pathlib import Path

from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.case_rag import CaseRag
from service.app.llm import LLMClient, LLMResult, LLMUnavailable
from service.app.main import create_app
from service.app.models import WitnessReplyData
from service.app.packet import CasePacket


def _app(runtime_dir):
    return create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=runtime_dir))


def test_trial_actions_are_backend_authoritative(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
        session_id = state["session_id"]
        assert {action["type"] for action in state["available_actions"]} == {"EXAMINE_EVIDENCE", "PRESENT_EVIDENCE", "CALL_WITNESS"}
        assert client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "Can you identify him?"}).status_code == 422

        state = client.post(f"/sessions/{session_id}/actions", json={"type": "EXAMINE_EVIDENCE", "evidence_id": "cdr"}).json()
        assert state["evidence"][0]["inspected"] is True
        assert state["performance"][1] == {"category": "Evidence Handling", "score": 1}
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "CALL_WITNESS"}).json()
        assert state["events"][0]["type"] == "WitnessCalled"
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"}).json()
        assert state["feedback"]["metadata"]["score_delta"] == "2"
        assert [event["type"] for event in state["events"]] == ["StudentSpeak", "WitnessSpeak"]
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "END_EXAMINATION"}).json()
        assert state["stage"] == "closing"
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "SUBMIT_CLOSING", "text": "The fixed record leaves reasonable doubt."}).json()
        assert state["stage"] == "complete"
        assert state["available_actions"] == []
        assert state["events"][1]["type"] == "Verdict"


def test_trial_session_recovers_after_backend_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
        session_id = state["session_id"]
        client.post(f"/sessions/{session_id}/actions", json={"type": "CALL_WITNESS"})
    with TestClient(_app(tmp_path)) as client:
        recovered = client.get(f"/sessions/{session_id}")
    assert recovered.status_code == 200
    assert recovered.json()["stage"] == "examination"


def test_unused_unity_text_field_is_accepted_for_a_non_text_action(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
        response = client.post(f"/sessions/{state['session_id']}/actions", json={"type": "EXAMINE_EVIDENCE", "text": "", "evidence_id": "cdr"})
    assert response.status_code == 200


def test_trial_reaches_verdict_with_backend_owned_feedback(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        action_url = f"/sessions/{session_id}/actions"
        client.post(action_url, json={"type": "EXAMINE_EVIDENCE", "evidence_id": "cdr"})
        client.post(action_url, json={"type": "PRESENT_EVIDENCE", "evidence_id": "cdr"})
        client.post(action_url, json={"type": "CALL_WITNESS"})
        client.post(action_url, json={"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"})
        ruling = client.post(action_url, json={"type": "OBJECTION", "subtype": "SPECULATION"}).json()
        assert ruling["events"][1]["text"] == "Objection sustained."
        assert "Tip:" in ruling["feedback"]["text"]
        closing = client.post(action_url, json={"type": "END_EXAMINATION"}).json()
        assert closing["events"][0]["type"] == "WitnessReturned"
        complete = client.post(action_url, json={"type": "SUBMIT_CLOSING", "text": "The record does not identify Ahmed."}).json()
    assert complete["stage"] == "complete"
    assert complete["score"] == 11
    assert complete["feedback"]["metadata"]["category"] == "Argumentation"


def test_trial_store_migrates_sessions_created_before_performance_metrics(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
    path = tmp_path / "trial_sessions.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    stored[state["session_id"]].pop("performance")
    path.write_text(json.dumps(stored), encoding="utf-8")
    with TestClient(_app(tmp_path)) as client:
        recovered = client.get(f"/sessions/{state['session_id']}")
    assert recovered.status_code == 200
    assert len(recovered.json()["performance"]) == 4


def test_trial_session_store_has_bounded_local_retention(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_ids = [client.post("/sessions").json()["session_id"] for _ in range(13)]
        assert client.get(f"/sessions/{session_ids[0]}").status_code == 404
        assert client.get(f"/sessions/{session_ids[-1]}").status_code == 200

    stored = json.loads((tmp_path / "trial_sessions.json").read_text(encoding="utf-8"))
    assert len(stored) == 12


def test_case_retrieval_is_case_scoped_for_witness_topics():
    packet = CasePacket.load(Path("simulation/legal/cases/ahmed_appeal"))
    rag = CaseRag(packet)
    expected = {
        "Could Sana clearly see or identify the person?": "record.identification",
        "What did the CDR show?": "record.cdr",
        "What did CCTV show?": "record.cctv",
        "Where was the knife recovered?": "record.recovery",
    }
    for question, reference in expected.items():
        passages, relevant = rag.retrieve("ahmed_appeal", question)
        assert relevant is True
        assert reference in {passage.reference_id for passage in passages}
        assert {passage.case_id for passage in passages} == {"ahmed_appeal"}


def test_unsupported_witness_question_is_explicit_and_persisted(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        action_url = f"/sessions/{session_id}/actions"
        client.post(action_url, json={"type": "CALL_WITNESS"})
        state = client.post(action_url, json={"type": "ASK_QUESTION", "text": "What was the weather?"}).json()
    witness = state["events"][1]
    assert witness["text"] == "The agreed record does not establish the requested fact."
    assert witness["metadata"] == {"record_refs": "case.scope", "answerable": "false"}


class _UnavailableWitnessClient(LLMClient):
    mode = "live"
    provider = "google"

    async def ready(self):
        return False, None, "offline"

    async def generate(self, system, payload, schema):
        raise LLMUnavailable("offline")


def test_unavailable_witness_model_does_not_advance_or_persist_action(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    with TestClient(create_app(settings, _UnavailableWitnessClient())) as client:
        session_id = client.post("/sessions").json()["session_id"]
        action_url = f"/sessions/{session_id}/actions"
        before = client.post(action_url, json={"type": "CALL_WITNESS"}).json()
        response = client.post(action_url, json={"type": "ASK_QUESTION", "text": "Could Sana identify the face?"})
        after = client.get(f"/sessions/{session_id}").json()
    assert response.status_code == 503
    assert after["score"] == before["score"]
    assert after["events"] == before["events"]


class _FixedWitnessClient(LLMClient):
    mode = "live"
    provider = "google"

    def __init__(self, answer: str, record_refs=("record.cdr",), answerable: bool = True) -> None:
        self._reply = WitnessReplyData(answer=answer, answerable=answerable, record_refs=list(record_refs))

    async def ready(self):
        return True, "fixed", "ready"

    async def generate(self, system, payload, schema):
        return LLMResult(data=self._reply, model="fixed", digest="fixed")


def test_faithful_witness_answer_quoting_record_clock_times_is_not_rejected_as_verbose(tmp_path):
    # A grounded two-sentence CDR answer contains "p.m." twice; the conciseness check must count
    # sentences, not dots, or every truthful CDR/CCTV answer 503s (observed live with gemini-3.6-flash).
    answer = (
        "The CDR showed that Ahmed's mobile phone connected to a broad-area tower between "
        "7:58 p.m. and 8:42 p.m. It does not place him inside Bilal's office."
    )
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    with TestClient(create_app(settings, _FixedWitnessClient(answer))) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        client.post(url, json={"type": "CALL_WITNESS"})
        response = client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show about Ahmed's phone location?"})
    assert response.status_code == 200
    events = response.json()["events"]
    assert events[1]["type"] == "WitnessSpeak"
    assert events[1]["text"] == answer


def test_genuinely_verbose_witness_answer_is_still_rejected_without_state_change(tmp_path):
    answer = "One sentence here. Two sentences now. Three of them. And a fourth. Plus a fifth."
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    with TestClient(create_app(settings, _FixedWitnessClient(answer))) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        before = client.post(url, json={"type": "CALL_WITNESS"}).json()
        response = client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show?"})
        after = client.get(f"/sessions/{session_id}").json()
    assert response.status_code == 503
    assert after["events"] == before["events"]
    assert after["score"] == before["score"]
    assert "SCRIPTED" not in json.dumps(after)


def test_evidence_points_are_awarded_once_per_item_and_action_after_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        for action_type in ("EXAMINE_EVIDENCE", "PRESENT_EVIDENCE"):
            response = client.post(url, json={"type": action_type, "evidence_id": "cdr"})
            assert response.status_code == 200
            assert response.json()["feedback"]["metadata"]["score_delta"] == "1"
        assert response.json()["score"] == 2

    with TestClient(_app(tmp_path)) as client:
        for action_type in ("EXAMINE_EVIDENCE", "PRESENT_EVIDENCE"):
            for _ in range(3):
                response = client.post(url, json={"type": action_type, "evidence_id": "cdr"})
                assert response.status_code == 200
                state = response.json()
                assert state["score"] == 2
                assert state["performance"][1]["score"] == 2
                assert state["feedback"]["metadata"]["score_delta"] == "0"
                assert state["events"], "Repeat review must still return the exhibit event."
        for action_type in ("EXAMINE_EVIDENCE", "PRESENT_EVIDENCE"):
            response = client.post(url, json={"type": action_type, "evidence_id": "cctv"})
            assert response.json()["feedback"]["metadata"]["score_delta"] == "1"
        assert response.json()["score"] == 4


def test_question_topic_and_objection_credit_cannot_be_farmed_after_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        client.post(url, json={"type": "CALL_WITNESS"})
        for action, expected in [
            ({"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"}, "2"),
            ({"type": "OBJECTION", "subtype": "SPECULATION"}, "2"),
            ({"type": "OBJECTION", "subtype": "HEARSAY"}, "-1"),
        ]:
            response = client.post(url, json=action)
            assert response.status_code == 200
            assert response.json()["feedback"]["metadata"]["score_delta"] == expected
        assert response.json()["score"] == 3

    with TestClient(_app(tmp_path)) as client:
        for action in [
            {"type": "ASK_QUESTION", "text": "Were you able to identify his face?"},
            {"type": "OBJECTION", "subtype": "SPECULATION"},
            {"type": "OBJECTION", "subtype": "HEARSAY"},
        ] * 3:
            response = client.post(url, json=action)
            assert response.status_code == 200
            state = response.json()
            assert state["feedback"]["metadata"]["score_delta"] == "0"
            assert state["score"] == 3
            assert len(state["scored_actions"]) == 3
            assert state["events"]
        client.post(url, json={"type": "END_EXAMINATION"})
        complete = client.post(url, json={"type": "SUBMIT_CLOSING", "text": "QA completion check."}).json()
        assert complete["stage"] == "complete"
        assert complete["score"] == 8
