"""The fuller fictional practice cases in legal/practice_cases must build, list and run a complete hearing."""
from pathlib import Path

from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app

FORMS = sorted((Path(__file__).parents[2] / "legal" / "practice_cases").glob("*.json"))


def test_there_are_practice_cases():
    assert len(FORMS) >= 4


def test_every_practice_case_is_listed_with_its_full_record(tmp_path: Path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False)
    with TestClient(create_app(settings)) as client:
        listed = client.get("/cases").json()
        ids = [item["case_id"] for item in listed]
        assert ids[0] == "ahmed_appeal"
        practice = [f"practice_{form.stem}" for form in FORMS]
        assert ids[1:1 + len(practice)] == practice  # straight after the built-in appeal, before the benchmark stubs
        for case_id in practice:
            summary = client.get(f"/cases/{case_id}")
            assert summary.status_code == 200, summary.text
            body = summary.json()
            assert len(body["issues"]) >= 3, case_id  # several issues plus relief, not a one-issue stub
            assert body["record"].count("[record.") >= 8, case_id
            assert "unreviewed" in body["review_status"].lower(), case_id


def test_every_practice_case_runs_a_full_hearing_to_a_verdict(tmp_path: Path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False)
    with TestClient(create_app(settings)) as client:
        for form in FORMS:
            case_id = f"practice_{form.stem}"
            created = client.post("/diaries", json={"case_id": case_id, "user_side": "appellant"})
            assert created.status_code == 200, created.text
            diary_id = created.json()["diary_id"]
            for text in ("The chain of evidence has a missing link on the agreed record.", "The trial court reversed the burden of proof.",
                         "The record does not support the finding.", "Any doubt must go to the appellant.", "Those are the closing submissions."):
                update = client.post(f"/diaries/{diary_id}/turns", json={"text": text, "advance": True})
                assert update.status_code == 200, f"{case_id}: {update.text}"
                assert update.json()["new_turns"], case_id  # the bench (and State counsel) replied
            closed = client.get(f"/diaries/{diary_id}?wait=true")
            assert closed.json()["status"] == "arguments_closed", closed.text
            verdict = client.post(f"/diaries/{diary_id}/verdict")
            assert verdict.status_code == 200, f"{case_id}: {verdict.text}"
            assert verdict.json()["verdict"]["outcome"], case_id
