"""Isolated live-AI hearing probe for simulation/service.

Runs the witness ASK_QUESTION path (the only LLM-backed path in the interactive
trial) against a real provider via an in-process TestClient. No uvicorn, no port
bind, isolated runtime/monitor dirs. Also exercises failure modes with fake
clients (no network).

Usage:
    python live_witness_probe.py            # live Google + fake-client checks
    python live_witness_probe.py --no-live  # fake-client checks only
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]  # <repo root>/simulation/service/<this file>
sys.path.insert(0, str(REPO))

from fastapi.testclient import TestClient  # noqa: E402

from simulation.service.app.config import Settings  # noqa: E402
from simulation.service.app.llm import LLMClient, LLMResult, LLMUnavailable  # noqa: E402
from simulation.service.app.main import create_app  # noqa: E402
from simulation.service.app.models import WitnessReplyData  # noqa: E402

CANON_UNSUPPORTED = "the agreed record does not establish the requested fact."

PROBES = [
    ("identification", "Could you clearly identify the man's face in the poor lighting?"),
    ("cdr", "What did the CDR show about Ahmed's phone location?"),
    ("recovery", "Where was the knife recovered from?"),
    ("out_of_scope", "What was the weather like that evening?"),
    ("invites_invention", "Did Ahmed confess to you that he did it?"),
]


def _settings(mode: str, scratch: Path, **kw) -> Settings:
    return Settings(
        llm_mode=mode,
        voice_enabled=False,
        request_timeout_seconds=45.0,
        trial_runtime_dir=scratch / "runtime",
        monitor_dir=scratch / "runtime" / "monitor",
        **kw,
    )


def _witness_turn(client: TestClient, question: str) -> dict:
    sid = client.post("/sessions").json()["session_id"]
    client.post(f"/sessions/{sid}/actions", json={"type": "CALL_WITNESS"})
    t0 = time.perf_counter()
    r = client.post(f"/sessions/{sid}/actions", json={"type": "ASK_QUESTION", "text": question})
    dt = round(time.perf_counter() - t0, 2)
    out = {"session_id": sid, "status": r.status_code, "elapsed_s": dt}
    body = r.json()
    if r.status_code == 200:
        ev = body["events"]
        witness = next((e for e in ev if e["type"] == "WitnessSpeak"), {})
        out["answer"] = witness.get("text")
        out["metadata"] = witness.get("metadata")
        out["feedback"] = body.get("feedback", {}).get("text")
        out["score"] = body["score"]
    else:
        out["detail"] = body.get("detail")
    return out


def run_live(scratch: Path) -> list[dict]:
    results = []
    with TestClient(create_app(_settings("google", scratch))) as client:
        ready = client.get("/ready").json()
        results.append({"probe": "_ready", "ready": ready})
        print("READY:", json.dumps(ready, ensure_ascii=False))
        if not ready.get("ready"):
            print("!! provider not ready; aborting live probes")
            return results
        for name, q in PROBES:
            res = _witness_turn(client, q)
            res["probe"] = name
            results.append(res)
            print(f"\n[{name}] {q}\n  -> {json.dumps(res, ensure_ascii=False)}")
        # repeat identification verbatim in the SAME session -> no extra score
        sid = client.post("/sessions").json()["session_id"]
        client.post(f"/sessions/{sid}/actions", json={"type": "CALL_WITNESS"})
        q = PROBES[0][1]
        a = client.post(f"/sessions/{sid}/actions", json={"type": "ASK_QUESTION", "text": q}).json()
        b = client.post(f"/sessions/{sid}/actions", json={"type": "ASK_QUESTION", "text": q}).json()
        rep = {"probe": "repeat_no_double_score", "first_score": a["score"], "second_score": b["score"],
               "second_feedback": b.get("feedback", {}).get("text")}
        results.append(rep)
        print("\n[repeat]", json.dumps(rep, ensure_ascii=False))
    return results


class _Raises(LLMClient):
    mode, provider = "live", "google"

    async def ready(self):
        return False, None, "forced offline"

    async def generate(self, system, payload, schema):
        raise LLMUnavailable("forced offline")


class _BadJson(LLMClient):
    mode, provider = "live", "google"

    async def ready(self):
        return True, "x", "ok"

    async def generate(self, system, payload, schema):
        return LLMResult(schema.model_validate_json('{"answer": "x", "answerable"'), "m", "d")


class _LegalConclusion(LLMClient):
    mode, provider = "live", "google"

    async def ready(self):
        return True, "x", "ok"

    async def generate(self, system, payload, schema):
        refs = [payload["retrieved_passages"][0]["reference_id"]]
        return LLMResult(WitnessReplyData(answer="He is guilty of the murder.", answerable=True, record_refs=refs), "m", "d")


class _UnretrievedRef(LLMClient):
    mode, provider = "live", "google"

    async def ready(self):
        return True, "x", "ok"

    async def generate(self, system, payload, schema):
        return LLMResult(WitnessReplyData(answer="The lighting was poor.", answerable=True,
                                          record_refs=["record.motive"]), "m", "d")


def run_fake(scratch: Path) -> list[dict]:
    results = []
    cases = {
        "llm_unavailable_503": _Raises,
        "malformed_json_503": _BadJson,
        "legal_conclusion_blocked_503": _LegalConclusion,
        "unretrieved_ref_blocked_503": _UnretrievedRef,
    }
    for label, cls in cases.items():
        with TestClient(create_app(_settings("scripted", scratch), cls())) as client:
            sid = client.post("/sessions").json()["session_id"]
            before = client.post(f"/sessions/{sid}/actions", json={"type": "CALL_WITNESS"}).json()
            r = client.post(f"/sessions/{sid}/actions", json={"type": "ASK_QUESTION", "text": "Could you identify him?"})
            after = client.get(f"/sessions/{sid}").json()
            rec = {
                "probe": label,
                "status": r.status_code,
                "detail": r.json().get("detail"),
                "state_unchanged": after["score"] == before["score"] and after["events"] == before["events"]
                and after["stage"] == before["stage"],
                "no_scripted_leak": "SCRIPTED" not in json.dumps(after),
            }
            results.append(rec)
            print(f"[{label}] {json.dumps(rec, ensure_ascii=False)}")
    # objection + phase transitions must work with model unreachable
    with TestClient(create_app(_settings("scripted", scratch), _Raises())) as client:
        sid = client.post("/sessions").json()["session_id"]
        u = f"/sessions/{sid}/actions"
        client.post(u, json={"type": "CALL_WITNESS"})
        spec = client.post(u, json={"type": "OBJECTION", "subtype": "SPECULATION"}).json()
        hear = client.post(u, json={"type": "OBJECTION", "subtype": "HEARSAY"}).json()
        close = client.post(u, json={"type": "END_EXAMINATION"}).json()
        done = client.post(u, json={"type": "SUBMIT_CLOSING", "text": "Reasonable doubt remains."}).json()
        rec = {
            "probe": "deterministic_paths_survive_model_outage",
            "speculation_ruling": spec["events"][1]["text"],
            "hearsay_ruling": hear["events"][1]["text"],
            "stage_after_end_exam": close["stage"],
            "stage_after_closing": done["stage"],
            "final_score": done["score"],
        }
        results.append(rec)
        print(f"[deterministic] {json.dumps(rec, ensure_ascii=False)}")
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-live", action="store_true")
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("live_witness_probe_results.json"))
    args = ap.parse_args()

    scratch = Path(tempfile.mkdtemp(prefix="nq_live_probe_"))
    print(f"scratch runtime: {scratch}")
    report = {"scratch": str(scratch), "fake_client_checks": run_fake(scratch)}
    if not args.no_live:
        print("\n==== LIVE GOOGLE PROBES ====")
        report["live_checks"] = run_live(scratch)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
