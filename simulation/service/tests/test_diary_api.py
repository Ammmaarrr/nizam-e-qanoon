from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app
from service.tests.test_api import BrokenClient


def _app(runtime_dir, client=None):
    return create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=runtime_dir, monitor_enabled=False), llm_client=client)


def _submit(client, diary_id, text, advance=True):
    response = client.post(f"/diaries/{diary_id}/turns", json={"text": text, "advance": advance})
    assert response.status_code == 200, response.text
    return response.json()


def test_diary_runs_the_rounds_and_remembers_every_turn(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        diary = client.post("/diaries", json={"user_side": "appellant"}).json()
        first = _submit(client, diary["diary_id"], "The appellant seeks acquittal: the circumstantial chain is incomplete.")
        assert [turn["speaker"] for turn in first["new_turns"]] == ["student", "judge"]
        assert first["new_turns"][0]["round"] == "opening" and first["diary"]["round"] == "grounds"
        _submit(client, diary["diary_id"], "Ground one: the first in-court identification is unsafe.")
        third = _submit(client, diary["diary_id"], "The recovery was from a shared storeroom.")
        # Entering the response round, State counsel speaks for an appellant's case.
        assert [turn["speaker"] for turn in third["new_turns"]] == ["student", "judge", "state_counsel"]
        assert third["diary"]["round"] == "response_rebuttal"
        stored = client.get(f"/diaries/{diary['diary_id']}").json()
        assert len(stored["turns"]) == 7 and all(turn["hearing"] == 1 for turn in stored["turns"])


def test_counsel_can_keep_arguing_within_a_round(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        diary_id = client.post("/diaries", json={}).json()["diary_id"]
        _submit(client, diary_id, "Opening point one.", advance=False)
        update = _submit(client, diary_id, "Opening point two.", advance=False)
        assert update["diary"]["round"] == "opening" and len(update["diary"]["turns"]) == 4


def test_adjourned_case_resumes_after_restart_with_a_recap_from_the_record(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        diary_id = client.post("/diaries", json={}).json()["diary_id"]
        _submit(client, diary_id, "The witness's section 161 statement recorded that she could not see his face.")
        adjourned = client.post(f"/diaries/{diary_id}/adjourn", json={"note": "for the State to produce the recovery memo"}).json()
        assert adjourned["status"] == "adjourned" and adjourned["hearings"][0]["closed_at"]
        assert client.post(f"/diaries/{diary_id}/turns", json={"text": "More."}).status_code == 409

    with TestClient(_app(tmp_path)) as client:  # a fresh backend process reads the same diary
        assert [item["diary_id"] for item in client.get("/diaries").json()] == [diary_id]
        resumed = client.post(f"/diaries/{diary_id}/resume").json()
        recap = resumed["new_turns"][0]
        assert recap["kind"] == "recap" and recap["speaker"] == "judge" and recap["hearing"] == 2
        assert "section 161 statement" in recap["text"]                      # the last submission, quoted
        assert "for the State to produce the recovery memo" in recap["text"]  # the adjournment note
        assert "remains pending: “Counsel, identify" in recap["text"]  # the bench's open direction
        assert resumed["diary"]["status"] == "in_hearing" and len(resumed["diary"]["hearings"]) == 2
        assert _submit(client, diary_id, "Continuing on identification.")["new_turns"][0]["hearing"] == 2


def test_closing_submission_closes_arguments(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        diary_id = client.post("/diaries", json={"user_side": "state"}).json()["diary_id"]
        for text in ("Opening.", "Grounds.", "Bench answer.", "Rebuttal.", "Closing."):
            update = _submit(client, diary_id, text)
        assert update["diary"]["status"] == "arguments_closed"
        assert all(turn["speaker"] != "state_counsel" for turn in update["diary"]["turns"])  # user is the State
        assert client.post(f"/diaries/{diary_id}/turns", json={"text": "One more."}).status_code == 409


def test_failed_model_call_leaves_the_diary_unchanged(tmp_path):
    with TestClient(_app(tmp_path, BrokenClient())) as client:
        diary_id = client.post("/diaries", json={}).json()["diary_id"]
        assert client.post(f"/diaries/{diary_id}/turns", json={"text": "Submission."}).status_code == 503
        assert client.get(f"/diaries/{diary_id}").json()["turns"] == []


def test_unknown_or_malformed_diary_ids_are_not_found(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        assert client.get("/diaries/" + "0" * 32).status_code == 404
        assert client.get("/diaries/..%2F..%2Fsecrets").status_code == 404
