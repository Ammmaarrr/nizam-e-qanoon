from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app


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
