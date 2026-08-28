from pathlib import Path

from fastapi.testclient import TestClient

from service.app.config import SIMULATION_ROOT, Settings
from service.app.llm import LLMClient, LLMUnavailable, _google_schema
from service.app.main import SCRIPTED_BANNER, _prompt_payload, create_app
from service.app.models import SessionRequest
from service.app.packet import CasePacket


REQUEST = {
    "case_id": "ahmed_appeal",
    "user_side": "appellant",
    "round": "grounds",
    "prompt_version": "judge_v1",
    "transcript": [
        {
            "speaker": "student",
            "text": "The CDR covers a broad area and does not place Ahmed inside the office.",
        }
    ],
}


class BrokenClient(LLMClient):
    mode = "live"
    provider = "ollama"
    model = "broken"

    async def ready(self):
        return False, None, "model missing"

    async def generate(self, system, payload, schema):
        raise LLMUnavailable("model missing")


def test_health_is_distinct_from_readiness():
    with TestClient(create_app(llm_client=BrokenClient())) as client:
        assert client.get("/health").json() == {"status": "ok"}
        readiness = client.get("/ready").json()
        assert readiness["ready"] is False
        assert readiness["detail"] == "model missing"


def test_voice_readiness_is_local_and_disabled_voice_rejects_audio():
    settings = Settings(llm_mode="scripted", voice_enabled=False)
    with TestClient(create_app(settings=settings)) as client:
        readiness = client.get("/voice/ready")
        rejected = client.post("/voice/stt", content=b"RIFF", headers={"content-type": "audio/wav"})
    assert readiness.status_code == 200
    assert readiness.json()["enabled"] is False
    assert rejected.status_code == 503


def test_voice_stt_requires_the_unity_wav_contract_before_loading_a_model():
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/voice/stt", content=b"not wav", headers={"content-type": "text/plain"})
    assert response.status_code == 415


def test_live_failure_is_visible_and_never_scripted():
    with TestClient(create_app(llm_client=BrokenClient())) as client:
        response = client.post("/session/respond", json=REQUEST)
    assert response.status_code == 503
    assert "model missing" in response.json()["detail"]
    assert SCRIPTED_BANNER not in response.text


def test_scripted_mode_is_prominently_labelled():
    settings = Settings(llm_mode="scripted")
    with TestClient(create_app(settings=settings)) as client:
        response = client.post("/session/respond", json=REQUEST)
    assert response.status_code == 200
    assert response.json()["mode"] == "scripted"
    assert response.json()["banner"] == SCRIPTED_BANNER


def test_scorecard_quotes_transcript_and_uses_packet_reference():
    settings = Settings(llm_mode="scripted")
    with TestClient(create_app(settings=settings)) as client:
        response = client.post("/session/scorecard", json=REQUEST)
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["transcript_quote"] == REQUEST["transcript"][0]["text"]
    assert item["reference_id"] == "SC-NAVEED-2021"


def test_case_packet_references_are_closed_and_review_gate_is_hard():
    directory = SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal"
    packet = CasePacket.load(directory)
    assert packet.case_id == "ahmed_appeal"
    assert packet.reviewer_approved(directory) is False
    assert packet.context_for_round("bench")["standing_burden"]["bearer"] == "State"


def test_state_counsel_cannot_be_used_against_state_student():
    body = REQUEST | {"user_side": "state", "prompt_version": "state_v1"}
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/session/respond", json=body)
    assert response.status_code == 422


def test_google_schema_preserves_named_properties():
    schema = _google_schema({"type": "object", "properties": {"speaker": {"type": "string"}}})
    assert schema["properties"]["speaker"] == {"type": "string"}


def test_packet_exposes_closed_record_reference_set():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    assert "record.recovery" in packet.record_references
    assert "record.cdr" in packet.record_references


def test_state_selector_uses_minimal_closed_context():
    settings = Settings(llm_mode="scripted")
    packet = CasePacket.load(settings.packet_dir)
    body = SessionRequest.model_validate(
        REQUEST | {"round": "response_rebuttal", "prompt_version": "state_v1"}
    )
    system, payload = _prompt_payload(packet, body, settings)
    assert "Select exactly one `id`" in system
    assert "do not generate response prose" in payload["mandatory_action"]
    assert {item["id"] for item in payload["allowed_state_arguments"]} == {
        "motive_and_timing",
        "identification_weight",
        "cumulative_subject_to_links",
    }
    assert "record_excerpt" not in payload
    assert "transcript" not in payload
    assert payload["latest_student_submission"] == REQUEST["transcript"][0]["text"]


def test_scripted_state_response_is_rendered_from_packet_argument():
    body = REQUEST | {"round": "response_rebuttal", "prompt_version": "state_v1"}
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/session/respond", json=body)
    assert response.status_code == 200
    data = response.json()
    assert data["speaker"] == "state_counsel"
    assert data["text"].startswith("The State submits")
    assert "cannot mutually convert an unproved link into proof" in data["text"]
    assert [citation["id"] for citation in data["citations"]] == ["SC-NAVEED-2021"]
