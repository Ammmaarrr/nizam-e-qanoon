"""np4_grade.py RESULTS PACKETS OUT [ARM_RESULTS ARM_CONFIG] : the np4 check read under its rule (D-258,
evals/results/np4-rule-2026-12-03.json).

Quality is read on `base` and `np4` only: one greedy reply per prompt, graded by the production checks on the packets
snapshotted before the test (PACKETS). A prompt citing a unit the release no longer serves is dropped from both arms before
any reply is graded. The *_k2 configurations give hours only.

With ARM_RESULTS and ARM_CONFIG the compared arm is that run's configuration instead of `np4`, still against the np4
check's `base` (D-260, the TPU writer: evals/results/tpu-writer-rule-2026-12-03.json, which also asks for at least
MIN_PER_HOUR answers an hour).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SLACK = 3
MIN_PER_HOUR = 20   # the TPU writer rule only


def verdict(n: int, errors: int, base: dict, np4: dict, per_hour: float | None = None,
            min_per_hour: float | None = None) -> dict:
    """the rule: every np4 request replied, clean and verified each at most SLACK below base over the same n prompts;
    with min_per_hour, the arm must also write at least that many answers an hour"""
    checks = dict(every_request_replied=errors == 0, clean=np4["clean"] >= base["clean"] - SLACK,
                  verified=np4["verified"] >= base["verified"] - SLACK)
    if min_per_hour is not None:
        checks["answers_per_hour"] = per_hour is not None and per_hour >= min_per_hour
    return dict(prompts=n, checks=checks, adopt=n > 0 and all(checks.values()))


def main() -> int:
    from nizam.generation.packet import from_record
    from nizam.generation.render import DatabaseReader
    from nizam.storage.db import connect
    from tools.finetune.grading import grade
    res = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    pk = {r["request_id"]: r["packet"] for r in map(json.loads, open(sys.argv[2], encoding="utf-8"))}
    cfg = res["configs"]
    arm = None
    if len(sys.argv) > 4:                 # another run's configuration takes np4's place
        other = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
        if other["prompts"] != res["prompts"]:
            raise SystemExit("the arm was not run on the np4 check's prompts")
        arm = other["configs"][sys.argv[5]]
        cfg = dict(base=cfg["base"], np4=arm)
        res["builds"] = dict(res["builds"], arm=other.get("builds"))
    rep = {n: {r["request_id"]: r for r in cfg[n].get("replies", [])} for n in ("base", "np4")}
    units = {i["unit_id"] for p in pk.values() for i in p["items"] if i.get("unit_id")}
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT id::text AS id FROM v_release_provision WHERE id = ANY(%s::uuid[])", (list(units),))
        live = {x["id"] if isinstance(x, dict) else x[0] for x in cur.fetchall()}
    stale = {k for k, p in pk.items() if any(i.get("unit_id") and i["unit_id"] not in live for i in p["items"])}
    missing_np4 = sorted(set(res["prompts"]) - set(rep["np4"]))
    errors = len(missing_np4) + sum(bool(r.get("error")) for r in rep["np4"].values())
    # a prompt base never answered cannot be compared; np4's missing replies are the rule's first check
    use = [k for k in res["prompts"] if k not in stale and k in rep["base"] and not rep["base"][k].get("error")
           and k in rep["np4"]]
    reader = DatabaseReader()
    out, rows = dict(), {}
    for n in ("base", "np4"):
        g = {k: grade(from_record(pk[k]), k.split(":", 1)[1], rep[n][k]["text"], rep[n][k].get("finish"), reader) for k in use}
        rows[n] = {k: dict(outcome=x.outcome, clean=x.clean, verified=x.verified, reason=x.reason[:160]) for k, x in g.items()}
        out[n] = dict(verified=sum(x.verified for x in g.values()), clean=sum(x.clean for x in g.values()),
                      claims=sum(x.claims for x in g.values()))
    out["identical"] = sum(rep["base"][k]["text"] == rep["np4"][k]["text"] for k in use)
    out["clean_lost"] = [k for k in use if rows["base"][k]["clean"] and not rows["np4"][k]["clean"]]
    out["clean_gained"] = [k for k in use if rows["np4"][k]["clean"] and not rows["base"][k]["clean"]]
    out["hours"] = {n: dict(replies=c.get("n"), ok=c.get("n_ok"), wall_s=c.get("wall_s"), per_hour=c.get("answers_per_hour"),
                            tokens=c.get("completion_tokens"), error=(c.get("error") or "")[:200]) for n, c in cfg.items()}
    out["dropped_stale"], out["np4_errors"] = sorted(stale), errors
    out["verdict"] = verdict(len(use), errors, out["base"], out["np4"],
                             *((arm.get("answers_per_hour"), MIN_PER_HOUR) if arm is not None else ()))
    Path(sys.argv[3]).write_text(json.dumps(dict(out, builds=res["builds"], grades=rows), indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
