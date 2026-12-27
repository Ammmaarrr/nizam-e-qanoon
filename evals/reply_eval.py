"""D-423: the reply layer measured on stored golden DEV answers (the test split is spent and is not read here).

    python evals/reply_eval.py RUN_DIR OUT.json [--live] [--replay PREV.json] [--limit N] [--workers 4]

RUN_DIR holds a writer run's prompts.json and results.json (e.g. /mnt/e/nizam-data/finetune/golddev-cmp/d384-post-b).
Each stored writer reply is re-graded through the production checks into a VerifiedAnswer (as evals/escalation_check.py
does); then the reply is composed:

  (default)   no model: every answer takes the composed path (the verified claims, grouped, limits, not-found, one
              question). Measures what the reader sees when the reply's call fails, and the record-only parts.
  --live      the base writer at NIZAM_WRITER_URL (NIZAM_WRITER_TOKEN), no adapter, exactly as the API calls it
              (answers.writer(base=True)); --workers calls at once (the server's slots).
  --replay    the completions stored in an earlier OUT.json, re-judged by today's checks (no model).

Every completion is kept in OUT.json, so a live run is paid for once and re-judged after any change to the checks.
OUT.json holds per answer: the reply shown (lines with by/claims/reason), the verdicts, and the measures; the summary
is printed. Nothing is written to the repository: the golden questions stay under /mnt/e/nizam-data.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation import reply as R  # noqa: E402
from nizam.generation import t1, t4  # noqa: E402
from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion, ProviderFailure  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.generation.render import DatabaseReader, render  # noqa: E402
from tools.kaggle.model_compare_grade import unfence  # noqa: E402

_OPENERS = re.compile(r"^(?:yes|no|not yet)\b", re.I)


def _opener_fits(answer_type, first: str) -> bool:
    """D-424 (policy /7): no reply opens with a bare Yes, No or Not yet; one that depends opens by saying so"""
    return not _OPENERS.match(first) and (answer_type != "depends" or first.lower().startswith("it depends"))


def verified(run: Path, limit: int | None):
    reader = DatabaseReader()
    prompts = {p["request_id"]: p for p in json.loads((run / "prompts.json").read_text(encoding="utf-8"))}
    out = []
    for r in json.loads((run / "results.json").read_text(encoding="utf-8")).get("replies", []):
        p = prompts.get(r["request_id"])
        if p is None or r.get("error") or p.get("task", "legal_answer") != "legal_answer":
            continue
        packet = from_record(p["packet"])
        req = GenerationRequest(request_id=r["request_id"], task="legal_answer", packet=packet)
        d = propose(req, ScriptedProvider(ProviderCompletion(text=unfence(r.get("text") or ""),
                                                             finish=r.get("finish") or "stop", model="candidate")))
        if not isinstance(d, Draft):
            continue
        final = t4.gate(t4.register(t1.apply(render(d, packet, reader), packet)), packet)
        if isinstance(final, t4.VerifiedAnswer):
            out.append((r["request_id"], packet, R.with_frame(final, packet, reader)))
        if limit and len(out) >= limit:
            break
    return out


class _Stored:
    def __init__(self, c):
        self.c = c

    def complete(self, req):
        if not self.c:
            return ProviderFailure("PROVIDER_UNAVAILABLE", "no stored completion")
        return ProviderCompletion(text=self.c["text"], finish=self.c["finish"], model=self.c.get("model") or "stored",
                                  usage=self.c.get("usage") or {})


class _Down:
    def complete(self, req):
        return ProviderFailure("PROVIDER_UNAVAILABLE", "offline run: the composed reply")


def lines_of(rep):
    out = [("short", x) for x in rep.short]
    out += [(f"section:{h}", x) for h, ls in rep.sections for x in ls]
    out += [("next_steps", x) for x in rep.next_steps] + [("changes_if", x) for x in rep.changes_if]
    out += [("limits", x) for x in rep.limits]
    out += [("applies", x) for x in rep.applies] + [("procedure", x) for x in rep.procedure]
    return out


def measure(answer, packet, rep) -> dict:
    kinds = {c.claim_id: b.kind for b in answer.blocks for c in b.claims}
    stated = {i for i, k in kinds.items() if k in R.STATED}
    shown = lines_of(rep)
    shown_ids = {i for _w, x in shown for i in x.claims}
    by_reply = {i for _w, x in shown if x.by == "reply" for i in x.claims}
    v = list(rep.verdicts)
    sent = list({x[0]: x for x in v if x[0] != "question_back" and "#" in x[0]}.values())   # its last verdict
    cond = [x for x in v if x[2] and str(x[2]).startswith("REPLY_CONDITION")]
    reasons = {}
    for x in v:
        if x[1] == "reject" and x[2]:
            k = str(x[2]).split(":")[0]
            reasons[k] = reasons.get(k, 0) + 1
    texts = [" ".join(x.text.lower().split()) for _w, x in shown]
    first = rep.short[0].text if rep.short else ""
    words = sum(len(x.text.split()) for _w, x in shown) + sum(len(t.split()) for t in rep.not_found)
    old_words = sum(len(c.text.split()) for b in answer.blocks for c in b.claims)
    return dict(
        stated=len(stated), stated_shown=len(stated & shown_ids), stated_by_reply=len(stated & by_reply),
        sentences=len(sent), sentences_passed=sum(1 for x in sent if x[1] == "pass"),
        condition_rejects=len(cond), reject_reasons=reasons, limits=len(rep.limit_items),
        limits_explained=sum(1 for _w, x in shown if x.by == "reply" and any(i.startswith("L") for i in x.claims)),
        not_found_claims=sum(1 for b in answer.blocks if b.kind == "coverage_limit" for _c in b.claims),
        not_found_shown=len(rep.not_found), duplicates=len(texts) - len(set(texts)),
        opener_ok=_opener_fits(rep.answer_type, first) if not rep.composed else None, answer_type=rep.answer_type,
        question=bool(rep.question), question_rejected=any(x[0] == "question_back" and x[1] == "reject" for x in v),
        lists=len(rep.lists), other_laws=len(rep.other_laws), applies=len(rep.applies), procedure=len(rep.procedure),
        next_steps=len(rep.next_steps), changes_if=len(rep.changes_if), sections=len(rep.sections),
        composed=rep.composed, failure=rep.failure, ms=rep.ms, words_shown=words, words_claims=old_words,
        tokens=(rep.completion.usage or {}).get("completion_tokens") if rep.completion else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("out")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--replay")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    items = verified(Path(a.run), a.limit)
    print(f"{len(items)} verified answers from {a.run}", flush=True)
    stored = {}
    if a.replay:
        stored = {x["request_id"]: x.get("completion") for x in json.loads(Path(a.replay).read_text())["answers"]}
    if a.live:
        from nizam.api.answers import writer
        prov = writer(base=True)
        if prov is None:
            sys.exit("NIZAM_WRITER_URL is not set")
    t0 = time.time()

    def one(it):
        rid, packet, ans = it
        p = prov if a.live else (_Stored(stored.get(rid)) if a.replay else _Down())
        t = time.perf_counter()
        rep = R.compose(ans, packet, p)
        m = measure(ans, packet, rep)
        m["wall_ms"] = round((time.perf_counter() - t) * 1000)
        rec = rep.record()
        return dict(request_id=rid, question=packet.question, territory=packet.territory, measures=m,
                    completion=rec["completion"], shown=rec["shown"], verdicts=rec["verdicts"],
                    claims=[dict(id=c.claim_id, kind=b.kind, text=c.text) for b in ans.blocks for c in b.claims])
    rows = []
    with ThreadPoolExecutor(a.workers if a.live else 1) as pool:
        for k, row in enumerate(pool.map(one, items), 1):
            rows.append(row)
            if k % 10 == 0:
                print(f"  {k}/{len(items)}  {time.time() - t0:.0f}s", flush=True)
    ms = [r["measures"] for r in rows]
    tot = lambda k: sum((x[k] or 0) for x in ms)  # noqa: E731
    reasons = {}
    for x in ms:
        for k, n in x["reject_reasons"].items():
            reasons[k] = reasons.get(k, 0) + n
    model = [x for x in ms if not x["composed"]]
    summary = dict(
        answers=len(ms), composed=sum(x["composed"] for x in ms),
        failures={f: sum(1 for x in ms if x["failure"] == f) for f in {x["failure"] for x in ms if x["failure"]}},
        stated=tot("stated"), stated_shown=tot("stated_shown"), stated_by_reply=tot("stated_by_reply"),
        sentences=tot("sentences"), sentences_passed=tot("sentences_passed"), condition_rejects=tot("condition_rejects"),
        reject_reasons=dict(sorted(reasons.items(), key=lambda kv: -kv[1])),
        limits=tot("limits"), limits_explained=tot("limits_explained"),
        not_found_claims=tot("not_found_claims"), not_found_shown=tot("not_found_shown"),
        duplicates=tot("duplicates"),
        opener_ok=f"{sum(1 for x in model if x['opener_ok'])}/{len(model)}",
        answer_types={t: sum(1 for x in model if x["answer_type"] == t) for t in {x["answer_type"] for x in model}},
        questions=tot("question"), questions_rejected=tot("question_rejected"),
        with_next_steps=sum(1 for x in ms if x["next_steps"]), with_changes_if=sum(1 for x in ms if x["changes_if"]),
        all_answers_fully_covered=sum(1 for x in ms if x["stated_shown"] == x["stated"]),
        words_shown_median=statistics.median([x["words_shown"] for x in ms]) if ms else None,
        words_claims_median=statistics.median([x["words_claims"] for x in ms]) if ms else None,
        reply_ms_median=statistics.median([x["ms"] for x in model if x["ms"]]) if any(x["ms"] for x in model) else None,
        reply_ms_p90=sorted([x["ms"] for x in model if x["ms"]])[int(0.9 * (len([x for x in model if x["ms"]]) - 1))]
        if any(x["ms"] for x in model) else None,
        tokens_median=statistics.median([x["tokens"] for x in model if x["tokens"]]) if any(x["tokens"] for x in model)
        else None, wall_s=round(time.time() - t0))
    Path(a.out).write_text(json.dumps(dict(run=a.run, mode="live" if a.live else ("replay" if a.replay else "composed"),
                                           summary=summary, answers=rows), ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
